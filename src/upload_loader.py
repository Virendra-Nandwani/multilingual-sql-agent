"""Multi-file CSV & Excel ingestion, period detection, and SQLite consolidation."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, List, Tuple

import pandas as pd

MAX_UPLOAD_FILES = 12
COMBINED_TABLE_NAME = "combined_reports"

_MONTH_MAP = {
    "jan": (1, "Jan"),
    "january": (1, "Jan"),
    "feb": (2, "Feb"),
    "february": (2, "Feb"),
    "mar": (3, "Mar"),
    "march": (3, "Mar"),
    "apr": (4, "Apr"),
    "april": (4, "Apr"),
    "may": (5, "May"),
    "jun": (6, "Jun"),
    "june": (6, "Jun"),
    "jul": (7, "Jul"),
    "july": (7, "Jul"),
    "aug": (8, "Aug"),
    "august": (8, "Aug"),
    "sep": (9, "Sep"),
    "sept": (9, "Sep"),
    "september": (9, "Sep"),
    "oct": (10, "Oct"),
    "october": (10, "Oct"),
    "nov": (11, "Nov"),
    "november": (11, "Nov"),
    "dec": (12, "Dec"),
    "december": (12, "Dec"),
}
_MONTH_NAMES_BY_NUM = {num: abbr for num, abbr in _MONTH_MAP.values()}


@dataclass
class LoadedTable:
    table_name: str
    source_label: str
    report_period: str
    period_order: int
    df: pd.DataFrame


@dataclass
class UploadSummary:
    db_path: Path
    tables: List[LoadedTable]
    has_combined: bool
    combined_table_name: str | None
    combined_rows: int
    file_count: int
    truncated_files: int


def sanitize_identifier(raw: str, fallback: str = "col") -> str:
    """Convert an arbitrary string into a safe lowercase SQLite identifier."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", str(raw).strip().lower()).strip("_")
    if not cleaned:
        cleaned = fallback
    if cleaned[0].isdigit():
        cleaned = f"{fallback}_{cleaned}"
    return cleaned


def deduplicate_names(names: Iterable[str]) -> List[str]:
    """Ensure every name in the sequence is unique by appending _2, _3, etc."""
    seen: dict[str, int] = {}
    unique: List[str] = []
    for name in names:
        count = seen.get(name, 0) + 1
        seen[name] = count
        unique.append(name if count == 1 else f"{name}_{count}")
    return unique


def _clean_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Sanitize and deduplicate DataFrame column names for SQLite compatibility."""
    out = df.copy()
    sanitized = [sanitize_identifier(str(c), fallback="col") for c in out.columns]
    out.columns = deduplicate_names(sanitized)
    return out


def extract_period_info(label: str, fallback_index: int = 1) -> Tuple[str, int]:
    """Infer a human-readable period label and chronological sort key from a file/sheet name."""
    text = str(label).strip()
    lowered = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
    tokens = lowered.split()

    year_match = re.search(r"\b(19\d{2}|20\d{2})\b", lowered)
    year = int(year_match.group(1)) if year_match else None

    # 1. Explicit YYYY-MM or MM-YYYY numeric patterns
    ym_match = re.search(r"\b(19\d{2}|20\d{2})\s+(0?[1-9]|1[0-2])\b", lowered)
    if ym_match:
        yr, mo = int(ym_match.group(1)), int(ym_match.group(2))
        return f"{_MONTH_NAMES_BY_NUM[mo]} {yr}", yr * 100 + mo

    my_match = re.search(r"\b(0?[1-9]|1[0-2])\s+(19\d{2}|20\d{2})\b", lowered)
    if my_match:
        mo, yr = int(my_match.group(1)), int(my_match.group(2))
        return f"{_MONTH_NAMES_BY_NUM[mo]} {yr}", yr * 100 + mo

    # 2. Month name tokens (e.g., Jan, February, Sept)
    for tok in tokens:
        if tok in _MONTH_MAP:
            mo, abbr = _MONTH_MAP[tok]
            if year is not None:
                return f"{abbr} {year}", year * 100 + mo
            return abbr, mo

    # 3. Quarter tokens (Q1..Q4)
    q_match = re.search(r"\bq([1-4])\b", lowered)
    if q_match:
        q = int(q_match.group(1))
        if year is not None:
            return f"Q{q} {year}", year * 100 + q * 3
        return f"Q{q}", q

    # 4. Month number markers like month_03, m03, m3
    m_num_match = re.search(r"\b(?:month|mon|m)\s*(0?[1-9]|1[0-2])\b", lowered)
    if m_num_match:
        mo = int(m_num_match.group(1))
        if year is not None:
            return f"{_MONTH_NAMES_BY_NUM[mo]} {year}", year * 100 + mo
        return f"Month {mo:02d}", mo

    # 5. Fallback to cleaned label preserving upload order
    stem = Path(text).stem if "." in text else text
    return stem or f"File {fallback_index}", 900000 + fallback_index


def are_schemas_compatible(tables: List[LoadedTable], min_jaccard: float = 0.65) -> bool:
    """Return True if 2+ tables share enough columns to be combined into a unified view."""
    if len(tables) < 2:
        return False
    base_cols = set(tables[0].df.columns)
    if not base_cols:
        return False
    for tbl in tables[1:]:
        other_cols = set(tbl.df.columns)
        union_size = len(base_cols | other_cols)
        if union_size == 0:
            return False
        jaccard = len(base_cols & other_cols) / union_size
        if jaccard < min_jaccard:
            return False
    return True


def _read_single_upload(uploaded_file: Any, start_index: int) -> List[LoadedTable]:
    """Read a CSV or XLSX file-like object into one or more LoadedTable instances."""
    filename = getattr(uploaded_file, "name", f"dataset_{start_index}.csv")
    suffix = Path(filename).suffix.lower()
    stem = Path(filename).stem

    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    loaded: List[LoadedTable] = []
    if suffix == ".csv":
        df = pd.read_csv(uploaded_file)
        if df.empty and len(df.columns) == 0:
            return []
        clean_df = _clean_columns(df)
        period_label, period_order = extract_period_info(stem, start_index)
        tbl_name = sanitize_identifier(stem, fallback="table")
        if tbl_name == COMBINED_TABLE_NAME:
            tbl_name = f"{tbl_name}_src"
        loaded.append(
            LoadedTable(
                table_name=tbl_name,
                source_label=filename,
                report_period=period_label,
                period_order=period_order,
                df=clean_df,
            )
        )
    elif suffix in {".xlsx", ".xlsm"}:
        sheets = pd.read_excel(uploaded_file, sheet_name=None, engine="openpyxl")
        non_empty_sheets = [
            (sheet_name, sdf)
            for sheet_name, sdf in sheets.items()
            if not (sdf.empty and len(sdf.columns) == 0)
        ]
        multi_sheet = len(non_empty_sheets) > 1
        for offset, (sheet_name, sdf) in enumerate(non_empty_sheets):
            clean_df = _clean_columns(sdf)
            if multi_sheet:
                raw_label = f"{stem}_{sheet_name}"
                source_label = f"{filename} :: {sheet_name}"
                # Prefer sheet name for period detection when workbook holds monthly sheets
                p_label, p_order = extract_period_info(str(sheet_name), start_index + offset)
                if p_order >= 900000:
                    p_label, p_order = extract_period_info(raw_label, start_index + offset)
            else:
                raw_label = stem
                source_label = filename
                p_label, p_order = extract_period_info(stem, start_index + offset)

            tbl_name = sanitize_identifier(raw_label, fallback="sheet")
            if tbl_name == COMBINED_TABLE_NAME:
                tbl_name = f"{tbl_name}_src"
            loaded.append(
                LoadedTable(
                    table_name=tbl_name,
                    source_label=source_label,
                    report_period=p_label,
                    period_order=p_order,
                    df=clean_df,
                )
            )
    else:
        raise ValueError(f"Unsupported file type for '{filename}'. Upload .csv or .xlsx files.")

    return loaded


def build_sqlite_from_uploads(
    uploaded_files: Iterable[Any],
    db_path: str | Path,
    combine_compatible: bool = True,
    max_files: int = MAX_UPLOAD_FILES,
) -> UploadSummary:
    """Ingest up to `max_files` CSV/Excel uploads into SQLite and consolidate compatible reports."""
    file_list = list(uploaded_files)
    truncated_files = max(0, len(file_list) - max_files)
    capped_files = file_list[:max_files]

    all_tables: List[LoadedTable] = []
    idx = 1
    for uf in capped_files:
        parsed = _read_single_upload(uf, start_index=idx)
        all_tables.extend(parsed)
        idx += max(1, len(parsed))

    if not all_tables:
        raise ValueError("No non-empty tables were found in the uploaded file(s).")

    # Ensure every individual table name is unique
    unique_names = deduplicate_names([t.table_name for t in all_tables])
    for tbl, uname in zip(all_tables, unique_names):
        tbl.table_name = uname

    target_path = Path(db_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    if target_path.exists():
        target_path.unlink()

    conn = sqlite3.connect(target_path)
    try:
        for tbl in all_tables:
            tbl.df.to_sql(tbl.table_name, conn, if_exists="replace", index=False)

        has_combined = False
        combined_rows = 0
        if combine_compatible and are_schemas_compatible(all_tables):
            frames: List[pd.DataFrame] = []
            for tbl in all_tables:
                frame = tbl.df.copy()
                if "source_file" not in frame.columns:
                    frame["source_file"] = tbl.source_label
                if "report_period" not in frame.columns:
                    frame["report_period"] = tbl.report_period
                if "period_order" not in frame.columns:
                    frame["period_order"] = tbl.period_order
                frames.append(frame)

            combined_df = pd.concat(frames, ignore_index=True, sort=False)
            if "period_order" in combined_df.columns:
                combined_df = combined_df.sort_values("period_order", kind="stable").reset_index(drop=True)
            combined_df.to_sql(COMBINED_TABLE_NAME, conn, if_exists="replace", index=False)
            has_combined = True
            combined_rows = len(combined_df)
    finally:
        conn.close()

    return UploadSummary(
        db_path=target_path,
        tables=all_tables,
        has_combined=has_combined,
        combined_table_name=COMBINED_TABLE_NAME if has_combined else None,
        combined_rows=combined_rows,
        file_count=len(capped_files),
        truncated_files=truncated_files,
    )
