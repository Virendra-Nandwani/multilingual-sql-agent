"""Self-correcting multilingual (English / Hinglish / Hindi) Text-to-SQL agent."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Tuple

from backend.app.core.sql_guard import ExecutionResult, execute_readonly_sql
from backend.app.services.llm_client import LLMBackend
from backend.app.services.schema_service import format_glossary, inspect_sqlite_schema
from backend.app.utils.language import resolve_query_language


@dataclass
class AttemptTrace:
    attempt: int
    sql: str
    intent_mapping: str
    success: bool
    row_count: int = 0
    error: str | None = None
    latency_ms: float = 0.0


@dataclass
class AgentResponse:
    question: str
    detected_language: str
    success: bool
    final_sql: str
    columns: List[str]
    rows: List[Tuple[Any, ...]]
    chart_type: str
    answer: str
    attempts: List[AttemptTrace] = field(default_factory=list)
    succeeded_on_attempt: int | None = None
    total_latency_ms: float = 0.0
    total_tokens: int = 0
    error: str | None = None

    @property
    def self_corrected(self) -> bool:
        """True only when an initial attempt failed/retried and a later attempt succeeded."""
        return self.succeeded_on_attempt is not None and self.succeeded_on_attempt > 1


def _parse_json_payload(raw_text: str) -> Dict[str, str]:
    """Parse LLM JSON output safely, with fallback extraction."""
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return {
                "intent_mapping": str(obj.get("intent_mapping", "")),
                "sql": str(obj.get("sql", "")),
                "chart_type": str(obj.get("chart_type", "table")).lower(),
            }
    except json.JSONDecodeError:
        pass

    sql_match = re.search(r"```(?:sql)?\s*(.*?)```", raw_text, flags=re.DOTALL | re.IGNORECASE)
    sql = sql_match.group(1).strip() if sql_match else raw_text.strip()
    return {"intent_mapping": "", "sql": sql, "chart_type": "table"}


def _infer_chart_type(columns: List[str], rows: List[Tuple[Any, ...]], suggested: str) -> str:
    """Validate or infer an appropriate visualization type from query results."""
    valid = {"bar", "line", "pie", "metric", "table"}
    if not rows or not columns:
        return "table"
    if len(rows) == 1 and len(columns) == 1:
        return "metric"
    if len(columns) >= 2 and len(rows) > 1:
        first_col = columns[0].lower()
        if any(k in first_col for k in ("date", "month", "year", "week", "day")):
            return "line"
        if suggested in {"bar", "line", "pie"}:
            return suggested
        return "bar"
    return suggested if suggested in valid else "table"


class MultilingualSQLAgent:
    """Text-to-SQL agent supporting Hindi, Hinglish, and English with self-correction."""

    def __init__(
        self,
        db_path: str | Path,
        llm: LLMBackend,
        max_retries: int = 3,
        default_limit: int = 200,
        timeout_sec: float = 5.0,
        max_limit: int | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.llm = llm
        self.max_retries = max_retries
        self.default_limit = default_limit
        self.timeout_sec = timeout_sec
        self.max_limit = max_limit
        self.schema_text = inspect_sqlite_schema(self.db_path)
        self.glossary_text = format_glossary()

    def _build_generation_messages(self, question: str, language: str) -> List[Dict[str, str]]:
        system_prompt = (
            "You are a senior Data Analyst who translates English, Hinglish, and Hindi (Devanagari) "
            "questions into accurate, read-only SQLite queries.\n\n"
            f"{self.schema_text}\n\n"
            f"{self.glossary_text}\n\n"
            "STRICT RULES:\n"
            "1. Map Hindi/Hinglish business terms to the exact English table & column names in the schema.\n"
            "2. Use ONLY SQLite syntax (e.g., strftime('%Y-%m', order_date), DATE(MAX(order_date), '-1 month')).\n"
            "3. For relative dates ('last month', 'pichle mahine', 'pichle 3 mahine'), compute relative to "
            "(SELECT MAX(order_date) FROM orders) if orders.order_date exists, unless an explicit year/month is given.\n"
            "4. Match exact string casing from categorical hints (e.g., 'Completed', 'Electronics', 'Bengaluru').\n"
            "5. Output ONLY a single valid read-only SELECT or WITH query.\n"
            "6. Respond strictly as JSON with keys: "
            '{"intent_mapping": "<brief cross-lingual mapping>", "sql": "<SQLite SELECT query>", "chart_type": "bar|line|pie|metric|table"}.'
        )
        user_prompt = f"Detected Language: {language}\nUser Question: {question}"
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def _build_repair_messages(
        self,
        question: str,
        language: str,
        failed_sql: str,
        error_reason: str,
    ) -> List[Dict[str, str]]:
        system_prompt = (
            "You are a SQLite debugging expert. Fix the failed SQL query using the exact schema below.\n\n"
            f"{self.schema_text}\n\n"
            f"{self.glossary_text}\n\n"
            "Respond strictly as JSON with keys: "
            '{"intent_mapping": "<what you fixed>", "sql": "<corrected SQLite SELECT query>", "chart_type": "bar|line|pie|metric|table"}.'
        )
        user_prompt = (
            f"User Question ({language}): {question}\n"
            f"Failed SQL:\n{failed_sql}\n\n"
            f"Error / Issue:\n{error_reason}\n\n"
            "Fix the SQL query so it executes cleanly and answers the question accurately."
        )
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def _summarize_answer(
        self,
        question: str,
        language: str,
        sql: str,
        columns: List[str],
        rows: List[Tuple[Any, ...]],
    ) -> Tuple[str, float, int]:
        if not rows:
            no_data_msgs = {
                "Hindi": "माफ़ कीजिए, इस प्रश्न के लिए डेटाबेस में कोई मेल खाने वाला रिकॉर्ड नहीं मिला।",
                "Hinglish": "Is sawaal ke liye database mein koi matching record nahi mila.",
                "English": "No matching records were found in the database for this question.",
            }
            return no_data_msgs.get(language, no_data_msgs["English"]), 0.0, 0

        preview_rows = rows[:20]
        lang_instruction = {
            "Hindi": "Write the answer in natural Hindi (Devanagari script).",
            "Hinglish": "Write the answer in natural Hinglish (Hindi words written in English/Roman script, easy business tone).",
            "English": "Write the answer in clear, concise English.",
        }.get(language, "Write the answer in clear, concise English.")

        system_prompt = (
            "You are a helpful Data Analyst summarizing SQL query results. "
            f"{lang_instruction} "
            "Use ONLY the numbers and facts present in the returned rows. Do not invent values. "
            "Keep it concise (2-4 sentences)."
        )
        user_prompt = (
            f"Question: {question}\n"
            f"Executed SQL:\n{sql}\n"
            f"Columns: {columns}\n"
            f"Rows (top {len(preview_rows)} of {len(rows)}): {preview_rows}"
        )
        resp = self.llm.chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
            json_mode=False,
        )
        return resp.content.strip(), resp.latency_ms, resp.total_tokens

    def run(
        self,
        question: str,
        summarize: bool = True,
        language: str | None = "auto",
    ) -> AgentResponse:
        resolved_language = resolve_query_language(question, language)
        attempts: List[AttemptTrace] = []
        total_latency = 0.0
        total_tokens = 0

        messages = self._build_generation_messages(question, resolved_language)
        empty_retry_used = False
        last_exec: ExecutionResult | None = None
        last_chart_suggestion = "table"

        for attempt_idx in range(1, self.max_retries + 2):
            llm_resp = self.llm.chat(messages, temperature=0.0, json_mode=True)
            total_latency += llm_resp.latency_ms
            total_tokens += llm_resp.total_tokens

            parsed = _parse_json_payload(llm_resp.content)
            candidate_sql = parsed["sql"]
            last_chart_suggestion = parsed["chart_type"]

            exec_res = execute_readonly_sql(
                self.db_path,
                candidate_sql,
                default_limit=self.default_limit,
                timeout_sec=self.timeout_sec,
                max_limit=self.max_limit,
            )
            last_exec = exec_res

            # If SQL executed cleanly, check whether 0 rows warrants one verification retry
            if exec_res.success and len(exec_res.rows) == 0 and not empty_retry_used and attempt_idx <= self.max_retries:
                empty_retry_used = True
                attempts.append(
                    AttemptTrace(
                        attempt=attempt_idx,
                        sql=exec_res.normalized_sql,
                        intent_mapping=parsed["intent_mapping"],
                        success=False,
                        row_count=0,
                        error="Query returned 0 rows; verifying string values / date filters.",
                        latency_ms=llm_resp.latency_ms,
                    )
                )
                messages = self._build_repair_messages(
                    question=question,
                    language=resolved_language,
                    failed_sql=exec_res.normalized_sql,
                    error_reason=(
                        "Query executed without syntax errors but returned 0 rows. "
                        "Double-check exact categorical string casing, city/category spellings, "
                        "or relative date bounds against DATE_RANGE in the schema."
                    ),
                )
                continue

            attempts.append(
                AttemptTrace(
                    attempt=attempt_idx,
                    sql=exec_res.normalized_sql or candidate_sql,
                    intent_mapping=parsed["intent_mapping"],
                    success=exec_res.success,
                    row_count=len(exec_res.rows),
                    error=exec_res.error,
                    latency_ms=llm_resp.latency_ms,
                )
            )

            if exec_res.success:
                chart_type = _infer_chart_type(
                    exec_res.columns, exec_res.rows, last_chart_suggestion
                )
                answer = ""
                if summarize:
                    answer, sum_lat, sum_tok = self._summarize_answer(
                        question,
                        resolved_language,
                        exec_res.normalized_sql,
                        exec_res.columns,
                        exec_res.rows,
                    )
                    total_latency += sum_lat
                    total_tokens += sum_tok

                return AgentResponse(
                    question=question,
                    detected_language=resolved_language,
                    success=True,
                    final_sql=exec_res.normalized_sql,
                    columns=exec_res.columns,
                    rows=exec_res.rows,
                    chart_type=chart_type,
                    answer=answer,
                    attempts=attempts,
                    succeeded_on_attempt=attempt_idx,
                    total_latency_ms=round(total_latency, 2),
                    total_tokens=total_tokens,
                )

            if attempt_idx <= self.max_retries:
                messages = self._build_repair_messages(
                    question=question,
                    language=resolved_language,
                    failed_sql=exec_res.normalized_sql or candidate_sql,
                    error_reason=exec_res.error or "Unknown execution failure.",
                )

        return AgentResponse(
            question=question,
            detected_language=resolved_language,
            success=False,
            final_sql=last_exec.normalized_sql if last_exec else "",
            columns=[],
            rows=[],
            chart_type="table",
            answer="Unable to generate a valid SQL query after maximum retries.",
            attempts=attempts,
            succeeded_on_attempt=None,
            total_latency_ms=round(total_latency, 2),
            total_tokens=total_tokens,
            error=last_exec.error if last_exec else "Unknown error",
        )
