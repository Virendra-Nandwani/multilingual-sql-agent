"""End-to-end FastAPI endpoint tests using temporary DBs and mocked LLM responses."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app


class TestAppStartupAndHealth:
    def test_app_startup_and_root(self, client: TestClient) -> None:
        resp = client.get("/")
        assert resp.status_code == 200
        body = resp.json()
        assert body["docs"] == "/docs"
        assert body["health"] == "/api/health"

        # Swagger OpenAPI JSON should expose all required endpoints
        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        paths = openapi.json()["paths"]
        assert "/api/health" in paths
        assert "/api/schema" in paths
        assert "/api/query" in paths
        assert "/api/upload" in paths
        assert "/api/dashboard/summary" in paths

    def test_health_endpoint_never_exposes_api_key(
        self,
        temp_db_path: Path,
        temp_upload_dir: Path,
    ) -> None:
        secret = "gsk_super_secret_should_never_leak_12345"
        settings = Settings(
            groq_api_key=secret,
            database_path=str(temp_db_path),
            upload_dir=str(temp_upload_dir),
        )
        app = create_app(settings=settings)
        client = TestClient(app)

        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["database_connected"] is True
        assert data["database_exists"] is True
        assert data["table_count"] == 4
        assert data["active_dataset_type"] == "sample"
        assert data["llm_configured"] is True
        assert secret not in resp.text


class TestSchemaAndDashboardEndpoints:
    def test_schema_endpoint_returns_expected_structure(self, client: TestClient) -> None:
        resp = client.get("/api/schema")
        assert resp.status_code == 200
        data = resp.json()
        assert data["table_count"] == 4
        assert data["is_retail_schema"] is True
        table_names = [t["name"] for t in data["tables"]]
        assert set(table_names) == {"customers", "products", "orders", "order_items"}
        assert len(data["date_ranges"]) >= 1
        assert len(data["glossary"]) > 0
        assert "TABLE orders:" in data["schema_text"]

    def test_dashboard_summary_endpoint_for_retail_schema(self, client: TestClient) -> None:
        resp = client.get("/api/dashboard/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert data["dataset_type"] == "retail_india"
        assert data["is_retail_schema"] is True
        assert data["kpis"]["total_orders"] == 240
        assert data["kpis"]["revenue"] > 0
        assert len(data["breakdowns"]["monthly_trend"]) > 0
        assert len(data["breakdowns"]["by_category"]) == 4
        assert len(data["breakdowns"]["by_city"]) > 0


class TestQueryEndpoint:
    def test_query_requires_groq_key_when_not_overridden(self, client: TestClient) -> None:
        resp = client.post(
            "/api/query",
            json={"question": "Show total sales by city", "language": "auto"},
        )
        assert resp.status_code == 503
        assert resp.json()["error_code"] == "configuration_error"

    def test_query_validation_rejects_blank_question_and_bad_language(self, client: TestClient) -> None:
        resp_blank = client.post("/api/query", json={"question": "   ", "language": "auto"})
        assert resp_blank.status_code == 422

        resp_lang = client.post("/api/query", json={"question": "Show sales", "language": "French"})
        assert resp_lang.status_code == 422

    def test_english_query_valid_response_structure(self, client: TestClient, override_llm) -> None:
        sql_payload = json.dumps(
            {
                "intent_mapping": "sales -> SUM(total_amount)",
                "sql": "SELECT c.city, ROUND(SUM(o.total_amount), 2) AS total_sales FROM orders o JOIN customers c ON o.customer_id = c.customer_id WHERE o.status = 'Completed' GROUP BY c.city ORDER BY total_sales DESC",
                "chart_type": "bar",
            }
        )
        override_llm([sql_payload, "Bengaluru, Mumbai, and Delhi lead completed sales."])

        resp = client.post(
            "/api/query",
            json={"question": "Show total sales by city", "language": "auto"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["question"] == "Show total sales by city"
        assert data["requested_language"] == "auto"
        assert data["detected_language"] == "English"
        assert data["status"] == "success"
        assert data["success"] is True
        assert data["columns"] == ["city", "total_sales"]
        assert data["row_count"] == len(data["results"]) == len(data["rows"])
        assert data["row_count"] > 0
        assert data["self_corrected"] is False
        assert data["attempts_count"] == 1
        assert data["succeeded_on_attempt"] == 1
        assert data["latency_ms"] > 0
        assert data["total_tokens"] == 200
        assert data["error"] is None
        assert data["chart_recommendation"]["recommended_type"] == "bar"
        assert data["chart_recommendation"]["x_axis"] == "city"
        assert data["chart_recommendation"]["y_axis"] == "total_sales"

    def test_hinglish_query_with_self_correction(self, client: TestClient, override_llm) -> None:
        bad_payload = json.dumps(
            {
                "intent_mapping": "bikri -> fake_total",
                "sql": "SELECT c.city, SUM(o.fake_total) FROM orders o JOIN customers c ON o.customer_id = c.customer_id GROUP BY c.city",
                "chart_type": "bar",
            }
        )
        fixed_payload = json.dumps(
            {
                "intent_mapping": "fixed column to total_amount",
                "sql": "SELECT c.city, ROUND(SUM(o.total_amount), 2) AS bikri FROM orders o JOIN customers c ON o.customer_id = c.customer_id WHERE o.status = 'Completed' GROUP BY c.city ORDER BY bikri DESC",
                "chart_type": "bar",
            }
        )
        override_llm([bad_payload, fixed_payload, "Sabhi shehar ki bikri dikha di gayi hai."])

        resp = client.post(
            "/api/query",
            json={
                "question": "Pichle mahine me sabse zyada bikri kis shehar me hui?",
                "language": "auto",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["detected_language"] == "Hinglish"
        assert data["success"] is True
        assert data["self_corrected"] is True
        assert data["attempts_count"] == 2
        assert data["succeeded_on_attempt"] == 2
        assert data["attempts"][0]["success"] is False
        assert data["attempts"][1]["success"] is True

    def test_hindi_query(self, client: TestClient, override_llm) -> None:
        sql_payload = json.dumps(
            {
                "intent_mapping": "बिक्री -> total_amount",
                "sql": "SELECT p.category, ROUND(SUM(oi.line_total), 2) AS revenue FROM order_items oi JOIN orders o ON oi.order_id = o.order_id JOIN products p ON oi.product_id = p.product_id WHERE o.status = 'Completed' GROUP BY p.category ORDER BY revenue DESC",
                "chart_type": "bar",
            }
        )
        override_llm([sql_payload, "इलेक्ट्रॉनिक्स श्रेणी में सबसे ज़्यादा बिक्री हुई।"])

        resp = client.post(
            "/api/query",
            json={
                "question": "किस कैटेगरी में सबसे ज़्यादा बिक्री हुई?",
                "language": "auto",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["detected_language"] == "Hindi"
        assert data["success"] is True
        assert data["row_count"] == 4

    def test_invalid_sql_exhausts_retries_gracefully(self, client: TestClient, override_llm) -> None:
        bad_payload = json.dumps(
            {
                "intent_mapping": "unsafe attempt",
                "sql": "DROP TABLE orders;",
                "chart_type": "table",
            }
        )
        override_llm([bad_payload, bad_payload])

        resp = client.post(
            "/api/query",
            json={"question": "Drop orders table", "max_retries": 1},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "error"
        assert data["success"] is False
        assert data["self_corrected"] is False
        assert data["attempts_count"] == 2
        assert data["succeeded_on_attempt"] is None
        assert "select/with" in (data["error"] or "").lower()


class TestUploadEndpoint:
    def test_rejects_unsupported_file_type(self, client: TestClient) -> None:
        resp = client.post(
            "/api/upload",
            files=[("files", ("malware.exe", b"MZbinary", "application/octet-stream"))],
        )
        assert resp.status_code == 400
        assert resp.json()["error_code"] == "upload_validation_error"

    def test_rejects_empty_file(self, client: TestClient) -> None:
        resp = client.post(
            "/api/upload",
            files=[("files", ("empty.csv", b"", "text/csv"))],
        )
        assert resp.status_code == 400

    def test_rejects_oversized_file(self, client: TestClient) -> None:
        oversized = b"a" * (1024 * 1024 + 50)
        resp = client.post(
            "/api/upload",
            files=[("files", ("huge.csv", oversized, "text/csv"))],
        )
        assert resp.status_code == 400
        assert "maximum allowed size" in resp.json()["detail"].lower()

    def test_csv_and_excel_upload_sanitizes_name_and_activates_isolated_db(
        self,
        client: TestClient,
        temp_db_path: Path,
    ) -> None:
        original_bytes = temp_db_path.read_bytes()

        jan_df = pd.DataFrame({"Category": ["Electronics", "Fashion"], "Revenue": [1000, 500]})
        feb_df = pd.DataFrame({"Category": ["Electronics", "Fashion"], "Revenue": [1500, 700]})

        csv_bytes = jan_df.to_csv(index=False).encode("utf-8")
        xlsx_buf = io.BytesIO()
        with pd.ExcelWriter(xlsx_buf, engine="openpyxl") as writer:
            feb_df.to_excel(writer, sheet_name="Feb 2026", index=False)

        resp = client.post(
            "/api/upload",
            files=[
                ("files", ("../../sales_jan_2026.csv", csv_bytes, "text/csv")),
                (
                    "files",
                    (
                        "sales_feb_2026.xlsx",
                        xlsx_buf.getvalue(),
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    ),
                ),
            ],
            data={"combine_compatible": "true"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert data["file_count"] == 2
        assert data["has_combined"] is True
        assert data["combined_table_name"] == "combined_reports"
        assert data["combined_rows"] == 4

        # Original retail database must never be overwritten
        assert temp_db_path.read_bytes() == original_bytes

        # Schema & dashboard reflect the uploaded dataset
        schema_resp = client.get("/api/schema")
        assert schema_resp.status_code == 200
        assert schema_resp.json()["active_dataset_type"] == "uploaded"

        dash_resp = client.get("/api/dashboard/summary")
        assert dash_resp.status_code == 200
        assert dash_resp.json()["is_multi_period"] is True

        # Reset returns cleanly to sample DB
        reset_resp = client.post("/api/upload/reset")
        assert reset_resp.status_code == 200
        assert reset_resp.json()["active_dataset_type"] == "sample"
        assert client.get("/api/health").json()["active_dataset_type"] == "sample"
