"""Evaluate English, Hinglish, and Hindi Text-to-SQL Pass@1 vs Pass@Retry accuracy."""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from data.seed_db import DEFAULT_DB_PATH, seed_database
from src.llm_client import GroqClient
from src.sql_agent import MultilingualSQLAgent
from src.sql_guard import execute_readonly_sql


QUERIES_PATH = Path(__file__).resolve().parent / "queries.json"


def _normalize_cell(val: Any) -> Any:
    if isinstance(val, float):
        return round(val, 2)
    if isinstance(val, int):
        return float(val)
    return str(val).strip()


def normalize_rows(rows: List[Tuple[Any, ...]]) -> List[Tuple[Any, ...]]:
    """Normalize SQL result rows so numeric int/float formatting differences match cleanly."""
    normalized = [tuple(_normalize_cell(c) for c in row) for row in rows]
    return sorted(normalized, key=lambda r: tuple(str(x) for x in r))


def verify_ground_truth(db_path: Path, queries: List[Dict[str, Any]]) -> bool:
    """Offline sanity check: verify all ground-truth SQL queries run cleanly."""
    all_ok = True
    for item in queries:
        res = execute_readonly_sql(db_path, item["ground_truth_sql"])
        if not res.success or len(res.rows) == 0:
            print(f"[FAIL] {item['id']}: error={res.error}, rows={len(res.rows)}")
            all_ok = False
        else:
            print(f"[OK]   {item['id']} ({item['language']}): {len(res.rows)} row(s)")
    return all_ok


def run_live_benchmark(db_path: Path, queries: List[Dict[str, Any]], model: str | None) -> None:
    llm = GroqClient(model=model)
    agent = MultilingualSQLAgent(db_path=db_path, llm=llm, max_retries=3)

    stats = defaultdict(lambda: {"total": 0, "pass_1": 0, "pass_retry": 0, "exec_ok": 0})
    details = []

    for item in queries:
        lang = item["language"]
        gt_res = execute_readonly_sql(db_path, item["ground_truth_sql"])
        gt_rows = normalize_rows(gt_res.rows)

        pred = agent.run(item["question"], summarize=False)
        pred_rows = normalize_rows(pred.rows) if pred.success else []
        exact_match = pred.success and (pred_rows == gt_rows)

        stats[lang]["total"] += 1
        if pred.success:
            stats[lang]["exec_ok"] += 1
        if exact_match:
            stats[lang]["pass_retry"] += 1
            if pred.succeeded_on_attempt == 1:
                stats[lang]["pass_1"] += 1

        details.append(
            {
                "id": item["id"],
                "language": lang,
                "question": item["question"],
                "exec_ok": pred.success,
                "exact_match": exact_match,
                "succeeded_on_attempt": pred.succeeded_on_attempt,
                "latency_ms": pred.total_latency_ms,
                "final_sql": pred.final_sql,
                "error": pred.error,
            }
        )
        status_tag = "PASS" if exact_match else ("EXEC_ONLY" if pred.success else "FAIL")
        print(f"[{status_tag}] {item['id']} (attempt={pred.succeeded_on_attempt}, {pred.total_latency_ms}ms)")

    print("\n=== SUMMARY BY LANGUAGE ===")
    for lang in ("English", "Hinglish", "Hindi"):
        s = stats[lang]
        if s["total"] == 0:
            continue
        p1 = 100.0 * s["pass_1"] / s["total"]
        pr = 100.0 * s["pass_retry"] / s["total"]
        ex = 100.0 * s["exec_ok"] / s["total"]
        print(
            f"{lang:10s} | n={s['total']} | Pass@1={p1:5.1f}% | Pass@Retry={pr:5.1f}% | Gain=+{pr - p1:4.1f}% | ExecOK={ex:5.1f}%"
        )

    out_path = Path(__file__).resolve().parent / "last_benchmark_results.json"
    out_path.write_text(json.dumps(details, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved detailed results to {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Multilingual Self-Correcting SQL Agent.")
    parser.add_argument("--offline-check", action="store_true", help="Only validate ground-truth SQL queries locally.")
    parser.add_argument("--model", type=str, default=None, help="Optional Groq model override.")
    args = parser.parse_args()

    db_path = DEFAULT_DB_PATH
    if not db_path.exists():
        seed_database(db_path)

    queries = json.loads(QUERIES_PATH.read_text(encoding="utf-8"))

    if args.offline_check:
        ok = verify_ground_truth(db_path, queries)
        sys.exit(0 if ok else 1)

    run_live_benchmark(db_path, queries, model=args.model)


if __name__ == "__main__":
    main()
