"""Multi-file CSV & Excel ingestion, period detection, validation, and SQLite consolidation."""

from __future__ import annotations

import io
import re
import sqlite3
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, List, Sequence, Tuple

import pandas as pd

from backend.app.core.exceptions import UploadValidationError

MAX_UPLOAD_FILES = 12
COMBINED_TABLE_NAME = "combined_reports"
ALLOWED_UPLOAD_EXTENSIONS = {".csv", ".xlsx", ".xlsm"}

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


class _NamedBytesIO(io.BytesIO):
    """In-memory byte stream carrying a sanitized filename."""

    def __init__(self, data: bytes, name: str) -> None:
        super().__init__(data)
        self.name = name


def sanitize_filename(raw_name: str) -> str:
    """Strip any directory traversal components and return a safe base filename."""
    cleaned = (raw_name or "").replace("\\", "/")
    base = Path(cleaned).name.strip()
    if not base or base in {".", ".."}:
        raise UploadValidationError("Invalid uploaded filename.")
    return base


def validate_upload_metadata(
    filename: str,
    size_bytes: int,
    max_file_size_bytes: int,
) -> str:
    """Validate uploaded file extension and size; return sanitized filename."""
    safe_name = sanitize_filename(filename)
    suffix = Path(safe_name).suffix.lower()
    if suffix not in ALLOWED_UPLOAD_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_UPLOAD_EXTENSIONS))
        raise UploadValidationError(
            f"Unsupported file type for '{safe_name}'. Allowed extensions: {allowed}."
        )
    if size_bytes <= 0:
        raise UploadValidationError(f"Uploaded file '{safe_name}' is empty.")
    if size_bytes > max_file_size_bytes:
        max_mb = max_file_size_bytes / (1024 * 1024)
        raise UploadValidationError(
            f"File '{safe_name}' exceeds maximum allowed size of {max_mb:.1f} MB."
        )
    return safe_name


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

    ym_match = re.search(r"\b(19\d{2}|20\d{2})\s+(0?[1-9]|1[0-2])\b", lowered)
    if ym_match:
        yr, mo = int(ym_match.group(1)), int(ym_match.group(2))
        return f"{_MONTH_NAMES_BY_NUM[mo]} {yr}", yr * 100 + mo

    my_match = re.search(r"\b(0?[1-9]|1[0-2])\s+(19\d{2}|20\d{2})\b", lowered)
    if my_match:
        mo, yr = int(my_match.group(1)), int(my_match.group(2))
        return f"{_MONTH_NAMES_BY_NUM[mo]} {yr}", yr * 100 + mo

    for tok in tokens:
        if tok in _MONTH_MAP:
            mo, abbr = _MONTH_MAP[tok]
            if year is not None:
                return f"{abbr} {year}", year * 100 + mo
            return abbr, mo

    q_match = re.search(r"\bq([1-4])\b", lowered)
    if q_match:
        q = int(q_match.group(1))
        if year is not None:
            return f"Q{q} {year}", year * 100 + q * 3
        return f"Q{q}", q

    m_num_match = re.search(r"\b(?:month|mon|m)\s*(0?[1-9]|1[0-2])\b", lowered)
    if m_num_match:
        mo = int(m_num_match.group(1))
        if year is not None:
            return f"{_MONTH_NAMES_BY_NUM[mo]} {year}", year * 100 + mo
        return f"Month {mo:02d}", mo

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
    raw_name = getattr(uploaded_file, "name", f"dataset_{start_index}.csv")
    filename = sanitize_filename(raw_name)
    suffix = Path(filename).suffix.lower()
    stem = Path(filename).stem

    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    loaded: List[LoadedTable] = []
    if suffix == ".csv":
        try:
            df = pd.read_csv(uploaded_file)
        except Exception as exc:
            raise UploadValidationError(f"Failed to parse CSV '{filename}': {exc}") from exc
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
        try:
            sheets = pd.read_excel(uploaded_file, sheet_name=None, engine="openpyxl")
        except Exception as exc:
            raise UploadValidationError(f"Failed to parse Excel workbook '{filename}': {exc}") from exc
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
        raise UploadValidationError(
            f"Unsupported file type for '{filename}'. Upload .csv, .xlsx, or .xlsm files."
        )

    return loaded


def build_sqlite_from_uploads(
    uploaded_files: Iterable[Any],
    db_path: str | Path,
    combine_compatible: bool = True,
    max_files: int = MAX_UPLOAD_FILES,
    protected_paths: Sequence[Path] = (),
) -> UploadSummary:
    """Ingest up to `max_files` CSV/Excel uploads into an isolated SQLite DB."""
    target_path = Path(db_path).resolve()
    for protected in protected_paths:
        if target_path == Path(protected).resolve():
            raise UploadValidationError("Refusing to overwrite a protected database file.")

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
        raise UploadValidationError("No non-empty tables were found in the uploaded file(s).")

    unique_names = deduplicate_names([t.table_name for t in all_tables])
    for tbl, uname in zip(all_tables, unique_names):
        tbl.table_name = uname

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


def ingest_upload_payloads(
    files: Sequence[Tuple[str, bytes]],
    upload_dir: Path,
    combine_compatible: bool = True,
    max_files: int = MAX_UPLOAD_FILES,
    max_file_size_bytes: int = 20 * 1024 * 1024,
    protected_paths: Sequence[Path] = (),
) -> UploadSummary:
    """Validate raw uploaded payloads and write them into a UUID-named isolated SQLite DB."""
    if not files:
        raise UploadValidationError("Please provide at least one CSV or Excel file.")

    # Validate every file before parsing (filename safety, type, non-empty, size)
    file_objs: List[_NamedBytesIO] = []
    for raw_name, content in files[:max_files]:
        safe_name = validate_upload_metadata(raw_name, len(content), max_file_size_bytes)
        file_objs.append(_NamedBytesIO(content, safe_name))

    # Still count truncated files accurately
    total_count = len(files)
    if total_count > max_files:
        for raw_name, content in files[max_files:]:
            validate_upload_metadata(raw_name, len(content), max_file_size_bytes)

    upload_dir_resolved = Path(upload_dir).resolve()
    upload_dir_resolved.mkdir(parents=True, exist_ok=True)
    isolated_db_path = (upload_dir_resolved / f"upload_{uuid.uuid4().hex}.db").resolve()

    # Double-check target stays inside upload_dir
    if upload_dir_resolved not in isolated_db_path.parents:
        raise UploadValidationError("Invalid upload target path.")

    summary = build_sqlite_from_uploads(
        file_objs,
        isolated_db_path,
        combine_compatible=combine_compatible,
        max_files=max_files,
        protected_paths=protected_paths,
    )
    summary.truncated_files = max(0, total_count - max_files)
    return summary
