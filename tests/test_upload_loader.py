"""Unit tests for multi-file CSV/Excel upload, period detection, and whole-year BI charts."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.chart_studio import (
    build_period_category_bar,
    build_period_category_heatmap,
    build_period_combo_chart,
    build_period_cumulative_chart,
    build_period_distribution_box,
    build_period_mom_growth_chart,
    build_period_summary_table,
    is_multi_period_df,
    pick_default_metrics,
)
from src.dashboard_data import load_table_names, load_table_preview
from src.upload_loader import (
    COMBINED_TABLE_NAME,
    MAX_UPLOAD_FILES,
    build_sqlite_from_uploads,
    extract_period_info,
)


class _NamedBytesIO(io.BytesIO):
    """In-memory file-like object with a `.name` attribute mimicking Streamlit UploadedFile."""

    def __init__(self, data: bytes, name: str) -> None:
        super().__init__(data)
        self.name = name


def _make_csv_upload(df: pd.DataFrame, name: str) -> _NamedBytesIO:
    buf = df.to_csv(index=False).encode("utf-8")
    return _NamedBytesIO(buf, name)


def _make_xlsx_upload(sheets: dict[str, pd.DataFrame], name: str) -> _NamedBytesIO:
    bio = io.BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as writer:
        for sheet_name, sdf in sheets.items():
            sdf.to_excel(writer, sheet_name=sheet_name, index=False)
    return _NamedBytesIO(bio.getvalue(), name)


class TestMultiFileUploadAndBI(unittest.TestCase):
    def test_extract_period_info_orders_chronologically(self) -> None:
        p_feb = extract_period_info("sales_feb_2026.csv", 1)
        p_jan = extract_period_info("2026-01_report.xlsx", 2)
        p_dec = extract_period_info("December_2026", 3)
        self.assertEqual(p_jan, ("Jan 2026", 202601))
        self.assertEqual(p_feb, ("Feb 2026", 202602))
        self.assertEqual(p_dec, ("Dec 2026", 202612))
        self.assertTrue(p_jan[1] < p_feb[1] < p_dec[1])

    def test_mixed_csv_and_excel_consolidate_to_combined_reports(self) -> None:
        jan_df = pd.DataFrame({"Category": ["Electronics", "Fashion"], "Revenue": [1000, 500], "Profit": [200, 100]})
        feb_df = pd.DataFrame({"Category": ["Electronics", "Fashion"], "Revenue": [1400, 700], "Profit": [300, 150]})
        mar_df = pd.DataFrame({"Category": ["Electronics", "Grocery"], "Revenue": [1600, 400], "Profit": [350, 80]})

        uploads = [
            _make_csv_upload(mar_df, "mar_2026.csv"),
            _make_xlsx_upload({"Jan": jan_df, "Feb": feb_df}, "q1_2026.xlsx"),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "multi.db"
            summary = build_sqlite_from_uploads(uploads, db_path, combine_compatible=True)

            self.assertTrue(summary.has_combined)
            self.assertEqual(summary.combined_table_name, COMBINED_TABLE_NAME)
            self.assertEqual(summary.combined_rows, 6)
            self.assertEqual(summary.truncated_files, 0)

            tables = load_table_names(db_path)
            self.assertIn(COMBINED_TABLE_NAME, tables)
            self.assertIn("mar_2026", tables)
            self.assertIn("q1_2026_jan", tables)
            self.assertIn("q1_2026_feb", tables)

            combined_df, total_rows = load_table_preview(db_path, COMBINED_TABLE_NAME, limit=None)
            self.assertEqual(total_rows, 6)
            self.assertTrue(is_multi_period_df(combined_df))

            # Verify chronological order Jan -> Feb -> Mar
            ordered_periods = (
                combined_df[["period_order", "report_period"]]
                .drop_duplicates()
                .sort_values("period_order")["report_period"]
                .tolist()
            )
            self.assertEqual(ordered_periods, ["Jan", "Feb", "Mar 2026"])

            # Verify BI metrics & multi-period chart builders
            prim, sec, cat = pick_default_metrics(combined_df)
            self.assertEqual(prim, "revenue")
            self.assertEqual(sec, "profit")
            self.assertEqual(cat, "category")

            summary_tbl = build_period_summary_table(combined_df, prim, sec)
            self.assertEqual(len(summary_tbl), 3)
            self.assertAlmostEqual(float(summary_tbl["primary_total"].sum()), 5600.0)
            self.assertAlmostEqual(float(summary_tbl["share_pct"].sum()), 100.0)

            self.assertIsNotNone(build_period_combo_chart(summary_tbl, prim, sec))
            self.assertIsNotNone(build_period_cumulative_chart(summary_tbl, prim, sec))
            self.assertIsNotNone(build_period_mom_growth_chart(summary_tbl, prim))
            self.assertIsNotNone(build_period_category_heatmap(combined_df, prim, cat))
            self.assertIsNotNone(build_period_category_bar(combined_df, prim, cat))
            self.assertIsNotNone(build_period_distribution_box(combined_df, prim))

    def test_max_12_files_cap_is_enforced(self) -> None:
        uploads = [
            _make_csv_upload(pd.DataFrame({"Revenue": [100 * i]}), f"month_{i:02d}.csv")
            for i in range(1, 15)
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "capped.db"
            summary = build_sqlite_from_uploads(uploads, db_path, max_files=MAX_UPLOAD_FILES)
            self.assertEqual(summary.file_count, 12)
            self.assertEqual(summary.truncated_files, 2)
            self.assertEqual(summary.combined_rows, 12)

    def test_incompatible_schemas_stay_separate_tables(self) -> None:
        uploads = [
            _make_csv_upload(pd.DataFrame({"customer_id": [1], "name": ["Asha"]}), "customers.csv"),
            _make_xlsx_upload({"Sheet1": pd.DataFrame({"sku": ["X1"], "stock": [50]})}, "inventory.xlsx"),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "separate.db"
            summary = build_sqlite_from_uploads(uploads, db_path, combine_compatible=True)
            self.assertFalse(summary.has_combined)
            self.assertIsNone(summary.combined_table_name)
            tables = load_table_names(db_path)
            self.assertEqual(sorted(tables), ["customers", "inventory"])


if __name__ == "__main__":
    unittest.main()
