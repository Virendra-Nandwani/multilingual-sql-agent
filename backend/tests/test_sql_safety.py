"""Tests for SQL safety guardrails, read-only SQLite connections, language detection, and agent retries."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from backend.app.agents.sql_agent import MultilingualSQLAgent
from backend.app.core.sql_guard import execute_readonly_sql, validate_readonly_sql
from backend.app.database.connection import check_database_health, get_readonly_connection
from backend.app.services.llm_client import list_groq_models, resolve_groq_model
from backend.app.utils.language import detect_query_language, resolve_query_language
from backend.tests.conftest import MockLLMBackend


class TestSQLSafetyAndConnections:
    def test_database_connection_and_health(self, temp_db_path: Path) -> None:
        health = check_database_health(temp_db_path)
        assert health["connected"] is True
        assert health["database_exists"] is True
        assert health["table_count"] == 4
        assert health["error"] is None

    def test_readonly_connection_blocks_writes(self, temp_db_path: Path) -> None:
        with get_readonly_connection(temp_db_path) as conn:
            with pytest.raises(sqlite3.OperationalError):
                conn.execute("DELETE FROM customers WHERE customer_id = 1;")

    def test_missing_database_health_returns_degraded(self, tmp_path: Path) -> None:
        missing = tmp_path / "does_not_exist.db"
        health = check_database_health(missing)
        assert health["connected"] is False
        assert health["database_exists"] is False

    @pytest.mark.parametrize(
        "unsafe_sql",
        [
            "INSERT INTO customers VALUES (99, 'X', 'Y', 'Z', 'Gold', '2025-01-01')",
            "UPDATE customers SET city = 'Hack' WHERE customer_id = 1",
            "DELETE FROM orders WHERE order_id = 1",
            "DROP TABLE orders;",
            "ALTER TABLE orders ADD COLUMN foo TEXT",
            "CREATE TABLE evil (id INT)",
            "PRAGMA table_info(orders)",
            "ATTACH DATABASE '/tmp/x.db' AS other",
            "SELECT * FROM orders; DROP TABLE orders;",
            "SELECT load_extension('evil')",
            "",
        ],
    )
    def test_unsafe_sql_is_rejected(self, temp_db_path: Path, unsafe_sql: str) -> None:
        guard = validate_readonly_sql(unsafe_sql)
        assert guard.is_safe is False
        assert guard.error is not None

        exec_res = execute_readonly_sql(temp_db_path, unsafe_sql)
        assert exec_res.success is False
        assert exec_res.rows == []

    def test_valid_select_and_cte_execute_safely(self, temp_db_path: Path) -> None:
        guard = validate_readonly_sql("SELECT city, COUNT(*) FROM customers GROUP BY city")
        assert guard.is_safe is True
        assert "LIMIT 200" in guard.normalized_sql

        # Keyword inside single-quoted string literal should remain allowed
        literal_guard = validate_readonly_sql("SELECT * FROM orders WHERE status = 'DELETE'")
        assert literal_guard.is_safe is True

        cte_sql = """
        WITH city_rev AS (
            SELECT c.city, SUM(o.total_amount) AS rev
            FROM orders o
            JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.status = 'Completed'
            GROUP BY c.city
        )
        SELECT city, ROUND(rev, 2) AS rev FROM city_rev ORDER BY rev DESC LIMIT 3
        """
        res = execute_readonly_sql(temp_db_path, cte_sql)
        assert res.success is True
        assert res.columns == ["city", "rev"]
        assert len(res.rows) == 3

    def test_max_limit_caps_excessive_limit(self) -> None:
        guard = validate_readonly_sql("SELECT * FROM orders LIMIT 9999", default_limit=200, max_limit=500)
        assert guard.is_safe is True
        assert "LIMIT 500" in guard.normalized_sql
        assert "LIMIT 9999" not in guard.normalized_sql

    def test_invalid_sql_returns_error(self, temp_db_path: Path) -> None:
        res = execute_readonly_sql(temp_db_path, "SELECT nonexistent_col FROM orders")
        assert res.success is False
        assert "no such column" in (res.error or "").lower()


class TestLanguageAndSelfCorrection:
    def test_language_detection_and_resolution(self) -> None:
        assert detect_query_language("किस शहर में सबसे ज़्यादा बिक्री हुई?") == "Hindi"
        assert detect_query_language("Pichle 3 mahine me sabse zyada bikri kis shehar me hui?") == "Hinglish"
        assert detect_query_language("Which city generated the highest revenue?") == "English"

        assert resolve_query_language("Show sales", "auto") == "English"
        assert resolve_query_language("Show sales", "hindi") == "Hindi"
        assert resolve_query_language("Show sales", "Hinglish") == "Hinglish"

    def test_self_correction_repairs_broken_column(self, temp_db_path: Path) -> None:
        bad_resp = json.dumps(
            {
                "intent_mapping": "bikri -> total_sales",
                "sql": "SELECT c.city, SUM(o.total_sales) FROM orders o JOIN customers c ON o.customer_id = c.customer_id GROUP BY c.city",
                "chart_type": "bar",
            }
        )
        fixed_resp = json.dumps(
            {
                "intent_mapping": "fixed column name to total_amount",
                "sql": "SELECT c.city, ROUND(SUM(o.total_amount), 2) AS revenue FROM orders o JOIN customers c ON o.customer_id = c.customer_id WHERE o.status = 'Completed' GROUP BY c.city ORDER BY revenue DESC",
                "chart_type": "bar",
            }
        )
        mock_llm = MockLLMBackend([bad_resp, fixed_resp, "Top cities ki completed bikri table mein dikhayi gayi hai."])
        agent = MultilingualSQLAgent(db_path=temp_db_path, llm=mock_llm, max_retries=3)
        res = agent.run("Sabhi shehar ki completed bikri dikhao")

        assert res.success is True
        assert res.self_corrected is True
        assert res.detected_language == "Hinglish"
        assert res.succeeded_on_attempt == 2
        assert len(res.attempts) == 2
        assert res.attempts[0].success is False
        assert res.attempts[1].success is True
        assert len(res.rows) > 0

    def test_empty_result_triggers_single_verification_retry(self, temp_db_path: Path) -> None:
        wrong_group_resp = json.dumps(
            {
                "intent_mapping": "Dilli -> Dilli",
                "sql": "SELECT c.city, COUNT(*) AS cnt FROM orders o JOIN customers c ON o.customer_id = c.customer_id WHERE c.city = 'Dilli' GROUP BY c.city",
                "chart_type": "bar",
            }
        )
        fixed_group_resp = json.dumps(
            {
                "intent_mapping": "Dilli -> Delhi",
                "sql": "SELECT c.city, COUNT(*) AS cnt FROM orders o JOIN customers c ON o.customer_id = c.customer_id WHERE c.city = 'Delhi' GROUP BY c.city",
                "chart_type": "bar",
            }
        )
        mock_llm = MockLLMBackend([wrong_group_resp, fixed_group_resp, "Delhi mein orders mile."])
        agent = MultilingualSQLAgent(db_path=temp_db_path, llm=mock_llm, max_retries=2)
        res = agent.run("Dilli mein kitne orders hue hain?")

        assert res.success is True
        assert res.self_corrected is True
        assert res.succeeded_on_attempt == 2
        assert res.rows[0][0] == "Delhi"

    def test_list_and_resolve_groq_models(self) -> None:
        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.json.return_value = {
            "data": [
                {"id": "whisper-large-v3"},
                {"id": "llama-3.1-8b-instant"},
                {"id": "openai/gpt-oss-120b"},
                {"id": "playai-tts"},
            ]
        }
        with patch("backend.app.services.llm_client.requests.get", return_value=fake_resp):
            models = list_groq_models("gsk_test")
            assert models == ["openai/gpt-oss-120b", "llama-3.1-8b-instant"]
            resolved = resolve_groq_model("gsk_test", preferred="llama-3.3-70b-versatile")
            assert resolved == "openai/gpt-oss-120b"
