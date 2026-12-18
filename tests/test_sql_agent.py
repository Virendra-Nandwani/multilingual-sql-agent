"""Unit tests for language detection, SQL safety guardrails, and self-correction loop."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List
from unittest.mock import MagicMock, patch

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from data.seed_db import seed_database
from src.llm_client import LLMResponse, list_groq_models, resolve_groq_model
from src.schema_utils import detect_query_language
from src.sql_agent import MultilingualSQLAgent
from src.sql_guard import execute_readonly_sql, validate_readonly_sql


class MockLLMBackend:
    """Deterministic mock LLM backend returning queued responses."""

    def __init__(self, responses: List[str]) -> None:
        self._responses = list(responses)
        self.calls: List[List[Dict[str, str]]] = []

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> LLMResponse:
        self.calls.append(messages)
        if not self._responses:
            raise AssertionError("MockLLMBackend ran out of queued responses.")
        return LLMResponse(content=self._responses.pop(0), latency_ms=12.5, total_tokens=100)


class TestMultilingualSQLAgent(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls._tmpdir.name) / "test_retail.db"
        seed_database(cls.db_path, seed=42)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def test_language_detection(self) -> None:
        self.assertEqual(detect_query_language("किस शहर में सबसे ज़्यादा बिक्री हुई?"), "Hindi")
        self.assertEqual(
            detect_query_language("Pichle 3 mahine me sabse zyada bikri kis shehar me hui?"),
            "Hinglish",
        )
        self.assertEqual(
            detect_query_language("Which city generated the highest revenue?"),
            "English",
        )

    def test_sql_guard_blocks_mutations_and_multi_statements(self) -> None:
        self.assertFalse(validate_readonly_sql("DROP TABLE orders;").is_safe)
        self.assertFalse(validate_readonly_sql("DELETE FROM customers WHERE customer_id = 1").is_safe)
        self.assertFalse(validate_readonly_sql("SELECT * FROM orders; DROP TABLE orders;").is_safe)
        self.assertFalse(validate_readonly_sql("PRAGMA table_info(orders)").is_safe)

        ok = validate_readonly_sql("SELECT city, COUNT(*) FROM customers GROUP BY city")
        self.assertTrue(ok.is_safe)
        self.assertIn("LIMIT 200", ok.normalized_sql)

        # String literal containing 'DELETE' should not trigger false positive
        safe_literal = validate_readonly_sql("SELECT * FROM orders WHERE status = 'DELETE'")
        self.assertTrue(safe_literal.is_safe)

    def test_self_correction_repairs_broken_column(self) -> None:
        bad_resp = json.dumps(
            {
                "intent_mapping": "bikri -> total_sales",
                "sql": "SELECT city, SUM(total_sales) FROM orders o JOIN customers c ON o.customer_id = c.customer_id GROUP BY city",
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
        summary_resp = "Completed bikri ke hisaab se sabse aage top cities upar table mein dikhaye gaye hain."

        mock_llm = MockLLMBackend([bad_resp, fixed_resp, summary_resp])
        agent = MultilingualSQLAgent(db_path=self.db_path, llm=mock_llm, max_retries=3)
        res = agent.run("Sabhi shehar ki completed bikri dikhao")

        self.assertTrue(res.success)
        self.assertEqual(res.detected_language, "Hinglish")
        self.assertEqual(res.succeeded_on_attempt, 2)
        self.assertEqual(len(res.attempts), 2)
        self.assertFalse(res.attempts[0].success)
        self.assertIn("no such column", (res.attempts[0].error or "").lower())
        self.assertTrue(res.attempts[1].success)
        self.assertGreater(len(res.rows), 0)

    def test_empty_result_triggers_single_verification_retry(self) -> None:
        wrong_city_resp = json.dumps(
            {
                "intent_mapping": "Dilli -> Dilli",
                "sql": "SELECT COUNT(*) FROM orders o JOIN customers c ON o.customer_id = c.customer_id WHERE c.city = 'Dilli'",
                "chart_type": "metric",
            }
        )
        fixed_city_resp = json.dumps(
            {
                "intent_mapping": "Dilli -> Delhi",
                "sql": "SELECT COUNT(*) AS total_orders FROM orders o JOIN customers c ON o.customer_id = c.customer_id WHERE c.city = 'Delhi'",
                "chart_type": "metric",
            }
        )
        # Note: COUNT(*) returns 1 row (0) so let's test with GROUP BY which returns 0 rows on mismatch!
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
        agent = MultilingualSQLAgent(db_path=self.db_path, llm=mock_llm, max_retries=2)
        res = agent.run("Dilli mein kitne orders hue hain?")

        self.assertTrue(res.success)
        self.assertEqual(res.succeeded_on_attempt, 2)
        self.assertEqual(res.rows[0][0], "Delhi")

    def test_cte_with_query_executes_safely(self) -> None:
        cte_sql = """
        WITH city_rev AS (
            SELECT c.city, SUM(o.total_amount) AS rev
            FROM orders o
            JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.status = 'Completed'
            GROUP BY c.city
        )
        SELECT city, ROUND(rev, 2) FROM city_rev ORDER BY rev DESC LIMIT 3
        """
        exec_res = execute_readonly_sql(self.db_path, cte_sql)
        self.assertTrue(exec_res.success)
        self.assertEqual(len(exec_res.rows), 3)

    def test_list_and_resolve_groq_models_filters_audio_and_prioritizes(self) -> None:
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
        with patch("src.llm_client.requests.get", return_value=fake_resp):
            models = list_groq_models("gsk_test")
            self.assertEqual(models, ["openai/gpt-oss-120b", "llama-3.1-8b-instant"])
            resolved = resolve_groq_model("gsk_test", preferred="llama-3.3-70b-versatile")
            self.assertEqual(resolved, "openai/gpt-oss-120b")


if __name__ == "__main__":
    unittest.main()
