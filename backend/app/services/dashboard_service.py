"""Data loading, KPI computation, and JSON-ready dashboard summary helpers."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from backend.app.database.connection import get_readonly_connection
from backend.app.services.chart_service import (
    build_period_summary_table,
    get_analytical_categorical_columns,
    get_analytical_numeric_columns,
    is_multi_period_df,
    pick_default_metrics,
)
from backend.app.services.upload_service import COMBINED_TABLE_NAME

RETAIL_CORE_TABLES = {"customers", "products", "orders", "order_items"}


def _quote_ident(name: str) -> str:
    return '"' + str(name).replace('"', '""') + '"'


def _safe_float(value: Any, decimals: int = 2) -> float | None:
    if value is None:
        return None
    f = float(value)
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, decimals)


def load_table_names(db_path: str | Path) -> List[str]:
    """Return all user table names present in the SQLite database."""
    with get_readonly_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
        ).fetchall()
        return [r[0] for r in rows]


def is_retail_india_schema(db_path: str | Path) -> bool:
    """Return True if the SQLite database contains the Retail India star schema."""
    return RETAIL_CORE_TABLES.issubset(set(load_table_names(db_path)))


def load_table_preview(
    db_path: str | Path,
    table_name: str,
    limit: int | None = 500,
) -> tuple[pd.DataFrame, int]:
    """Load rows (optionally capped at `limit`) and total row count for a validated table."""
    valid_tables = set(load_table_names(db_path))
    if table_name not in valid_tables:
        raise ValueError(f"Unknown table: {table_name}")

    qt = _quote_ident(table_name)
    with get_readonly_connection(db_path) as conn:
        total_rows = int(conn.execute(f"SELECT COUNT(*) FROM {qt};").fetchone()[0])
        limit_clause = f" LIMIT {int(limit)}" if limit is not None else ""
        df = pd.read_sql_query(f"SELECT * FROM {qt}{limit_clause};", conn)
        return df, total_rows


def load_retail_fact_table(db_path: str | Path) -> pd.DataFrame:
    """Load joined order-item retail fact records with profit and calendar columns."""
    query = """
    SELECT
        oi.order_item_id,
        oi.order_id,
        o.order_date,
        o.status,
        o.payment_method,
        o.total_amount AS order_total,
        oi.quantity,
        oi.line_total,
        p.product_id,
        p.product_name,
        p.category,
        p.unit_price,
        p.cost_price,
        c.customer_id,
        c.name AS customer_name,
        c.city,
        c.state,
        c.tier AS customer_tier,
        c.signup_date
    FROM order_items oi
    JOIN orders o ON oi.order_id = o.order_id
    JOIN products p ON oi.product_id = p.product_id
    JOIN customers c ON o.customer_id = c.customer_id
    """
    with get_readonly_connection(db_path) as conn:
        df = pd.read_sql_query(query, conn)

    df["order_date"] = pd.to_datetime(df["order_date"])
    df["month"] = df["order_date"].dt.to_period("M").astype(str)
    df["month_label"] = df["order_date"].dt.strftime("%b %Y")
    df["weekday"] = df["order_date"].dt.day_name()
    df["line_cost"] = df["cost_price"] * df["quantity"]
    df["line_profit"] = df["line_total"] - df["line_cost"]
    return df


def format_inr(value: float) -> str:
    """Format a numeric INR value compactly using Indian numbering units."""
    abs_val = abs(value)
    sign = "-" if value < 0 else ""
    if abs_val >= 1e7:
        return f"{sign}₹{abs_val / 1e7:.2f} Cr"
    if abs_val >= 1e5:
        return f"{sign}₹{abs_val / 1e5:.2f} L"
    return f"{sign}₹{abs_val:,.0f}"


def _mom_delta_pct(monthly_series: pd.Series) -> float | None:
    """Compute month-over-month percentage change between the last two months."""
    if len(monthly_series) < 2:
        return None
    prev_val = float(monthly_series.iloc[-2])
    curr_val = float(monthly_series.iloc[-1])
    if prev_val == 0:
        return None
    return ((curr_val - prev_val) / abs(prev_val)) * 100.0


def compute_retail_kpis(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute executive KPI metrics and MoM deltas from filtered retail fact rows."""
    if df.empty:
        return {
            "revenue": 0.0,
            "completed_revenue": 0.0,
            "profit": 0.0,
            "margin_pct": 0.0,
            "total_orders": 0,
            "completed_orders": 0,
            "completion_rate": 0.0,
            "aov": 0.0,
            "units_sold": 0,
            "active_customers": 0,
            "return_cancel_rate": 0.0,
            "rev_delta_pct": None,
            "profit_delta_pct": None,
            "orders_delta_pct": None,
        }

    revenue = float(df["line_total"].sum())
    completed_df = df[df["status"] == "Completed"]
    completed_revenue = float(completed_df["line_total"].sum())
    profit = float(df["line_profit"].sum())
    margin_pct = (profit / revenue * 100.0) if revenue > 0 else 0.0

    total_orders = int(df["order_id"].nunique())
    completed_orders = int(completed_df["order_id"].nunique())
    completion_rate = (completed_orders / total_orders * 100.0) if total_orders > 0 else 0.0

    order_totals = df.groupby("order_id")["line_total"].sum()
    aov = float(order_totals.mean()) if not order_totals.empty else 0.0

    units_sold = int(df["quantity"].sum())
    active_customers = int(df["customer_id"].nunique())

    non_completed_orders = int(
        df.loc[df["status"].isin(["Returned", "Cancelled"]), "order_id"].nunique()
    )
    return_cancel_rate = (
        (non_completed_orders / total_orders * 100.0) if total_orders > 0 else 0.0
    )

    monthly = (
        df.sort_values("order_date")
        .groupby("month", sort=True)
        .agg(
            revenue=("line_total", "sum"),
            profit=("line_profit", "sum"),
            orders=("order_id", "nunique"),
        )
    )

    return {
        "revenue": revenue,
        "completed_revenue": completed_revenue,
        "profit": profit,
        "margin_pct": margin_pct,
        "total_orders": total_orders,
        "completed_orders": completed_orders,
        "completion_rate": completion_rate,
        "aov": aov,
        "units_sold": units_sold,
        "active_customers": active_customers,
        "return_cancel_rate": return_cancel_rate,
        "rev_delta_pct": _mom_delta_pct(monthly["revenue"]),
        "profit_delta_pct": _mom_delta_pct(monthly["profit"]),
        "orders_delta_pct": _mom_delta_pct(monthly["orders"]),
    }


def _build_retail_summary(db_path: Path, tables: List[str]) -> Dict[str, Any]:
    df = load_retail_fact_table(db_path)
    raw_kpis = compute_retail_kpis(df)
    kpis = {
        "revenue": round(raw_kpis["revenue"], 2),
        "revenue_formatted": format_inr(raw_kpis["revenue"]),
        "completed_revenue": round(raw_kpis["completed_revenue"], 2),
        "completed_revenue_formatted": format_inr(raw_kpis["completed_revenue"]),
        "profit": round(raw_kpis["profit"], 2),
        "profit_formatted": format_inr(raw_kpis["profit"]),
        "margin_pct": round(raw_kpis["margin_pct"], 2),
        "total_orders": raw_kpis["total_orders"],
        "completed_orders": raw_kpis["completed_orders"],
        "completion_rate": round(raw_kpis["completion_rate"], 2),
        "aov": round(raw_kpis["aov"], 2),
        "aov_formatted": format_inr(raw_kpis["aov"]),
        "units_sold": raw_kpis["units_sold"],
        "active_customers": raw_kpis["active_customers"],
        "return_cancel_rate": round(raw_kpis["return_cancel_rate"], 2),
        "rev_delta_pct": _safe_float(raw_kpis["rev_delta_pct"]),
        "profit_delta_pct": _safe_float(raw_kpis["profit_delta_pct"]),
        "orders_delta_pct": _safe_float(raw_kpis["orders_delta_pct"]),
    }

    monthly_df = (
        df.sort_values("order_date")
        .groupby(["month", "month_label"], sort=True, as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            profit=("line_profit", "sum"),
            orders=("order_id", "nunique"),
        )
    )
    monthly_trend = [
        {
            "month": str(r["month"]),
            "month_label": str(r["month_label"]),
            "revenue": round(float(r["revenue"]), 2),
            "profit": round(float(r["profit"]), 2),
            "orders": int(r["orders"]),
        }
        for _, r in monthly_df.iterrows()
    ]

    cat_df = (
        df.groupby("category", as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            profit=("line_profit", "sum"),
            units=("quantity", "sum"),
        )
        .sort_values("revenue", ascending=False)
    )
    category_breakdown = [
        {
            "category": str(r["category"]),
            "revenue": round(float(r["revenue"]), 2),
            "profit": round(float(r["profit"]), 2),
            "units": int(r["units"]),
        }
        for _, r in cat_df.iterrows()
    ]

    city_df = (
        df.groupby(["city", "state"], as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            profit=("line_profit", "sum"),
            orders=("order_id", "nunique"),
            customers=("customer_id", "nunique"),
        )
        .sort_values("revenue", ascending=False)
    )
    city_breakdown = [
        {
            "city": str(r["city"]),
            "state": str(r["state"]),
            "revenue": round(float(r["revenue"]), 2),
            "profit": round(float(r["profit"]), 2),
            "orders": int(r["orders"]),
            "customers": int(r["customers"]),
        }
        for _, r in city_df.iterrows()
    ]

    payment_df = (
        df.groupby("payment_method", as_index=False)
        .agg(revenue=("line_total", "sum"), orders=("order_id", "nunique"))
        .sort_values("revenue", ascending=False)
    )
    payment_breakdown = [
        {
            "payment_method": str(r["payment_method"]),
            "revenue": round(float(r["revenue"]), 2),
            "orders": int(r["orders"]),
        }
        for _, r in payment_df.iterrows()
    ]

    status_df = (
        df.groupby("status", as_index=False)
        .agg(orders=("order_id", "nunique"), revenue=("line_total", "sum"))
        .sort_values("orders", ascending=False)
    )
    status_breakdown = [
        {
            "status": str(r["status"]),
            "orders": int(r["orders"]),
            "revenue": round(float(r["revenue"]), 2),
        }
        for _, r in status_df.iterrows()
    ]

    date_range = {
        "min_date": df["order_date"].min().strftime("%Y-%m-%d") if not df.empty else None,
        "max_date": df["order_date"].max().strftime("%Y-%m-%d") if not df.empty else None,
    }

    table_counts: Dict[str, int] = {}
    with get_readonly_connection(db_path) as conn:
        for table in tables:
            qt = _quote_ident(table)
            table_counts[table] = int(conn.execute(f"SELECT COUNT(*) FROM {qt};").fetchone()[0])

    return {
        "dataset_type": "retail_india",
        "database_name": db_path.name,
        "is_retail_schema": True,
        "is_multi_period": False,
        "tables": tables,
        "table_row_counts": table_counts,
        "date_range": date_range,
        "kpis": kpis,
        "breakdowns": {
            "monthly_trend": monthly_trend,
            "by_category": category_breakdown,
            "by_city": city_breakdown,
            "by_payment_method": payment_breakdown,
            "by_status": status_breakdown,
        },
    }


def _build_generic_summary(db_path: Path, tables: List[str]) -> Dict[str, Any]:
    primary_table = COMBINED_TABLE_NAME if COMBINED_TABLE_NAME in tables else (tables[0] if tables else None)
    table_counts: Dict[str, int] = {}
    with get_readonly_connection(db_path) as conn:
        for table in tables:
            qt = _quote_ident(table)
            table_counts[table] = int(conn.execute(f"SELECT COUNT(*) FROM {qt};").fetchone()[0])

    if not primary_table:
        return {
            "dataset_type": "uploaded_generic",
            "database_name": db_path.name,
            "is_retail_schema": False,
            "is_multi_period": False,
            "tables": [],
            "table_row_counts": {},
            "date_range": None,
            "kpis": {},
            "breakdowns": {},
        }

    df, total_rows = load_table_preview(db_path, primary_table, limit=None)
    num_cols = get_analytical_numeric_columns(df)
    cat_cols = get_analytical_categorical_columns(df)
    missing_values = int(df.isna().sum().sum())
    multi_period = is_multi_period_df(df)

    kpis: Dict[str, Any] = {
        "primary_table": primary_table,
        "total_rows": total_rows,
        "total_columns": len(df.columns),
        "numeric_columns": len(num_cols),
        "categorical_columns": len(cat_cols),
        "missing_values": missing_values,
    }
    breakdowns: Dict[str, Any] = {}

    if multi_period:
        prim, sec, cat = pick_default_metrics(df)
        if prim:
            summary_df = build_period_summary_table(df, prim, sec)
            kpis["primary_metric"] = prim
            kpis["secondary_metric"] = sec
            kpis["primary_total"] = _safe_float(summary_df["primary_total"].sum())
            kpis["period_count"] = int(len(summary_df))
            breakdowns["period_summary"] = [
                {
                    "report_period": str(r["report_period"]),
                    "records": int(r["records"]),
                    "primary_total": _safe_float(r["primary_total"]),
                    "primary_avg": _safe_float(r["primary_avg"]),
                    "share_pct": _safe_float(r["share_pct"]),
                    "mom_growth_pct": _safe_float(r["mom_growth_pct"]),
                    "cum_primary": _safe_float(r["cum_primary"]),
                }
                for _, r in summary_df.iterrows()
            ]
            if cat:
                cat_agg = (
                    df.groupby(cat, as_index=False)[prim]
                    .sum()
                    .sort_values(prim, ascending=False)
                    .head(12)
                )
                breakdowns["by_category"] = [
                    {cat: str(r[cat]), prim: _safe_float(r[prim])}
                    for _, r in cat_agg.iterrows()
                ]

    return {
        "dataset_type": "uploaded_multi_period" if multi_period else "uploaded_generic",
        "database_name": db_path.name,
        "is_retail_schema": False,
        "is_multi_period": multi_period,
        "tables": tables,
        "table_row_counts": table_counts,
        "date_range": None,
        "kpis": kpis,
        "breakdowns": breakdowns,
    }


def build_dashboard_summary(db_path: str | Path) -> Dict[str, Any]:
    """Build a JSON-serializable dashboard summary for the active SQLite database."""
    resolved = Path(db_path).resolve()
    tables = load_table_names(resolved)
    if RETAIL_CORE_TABLES.issubset(set(tables)):
        return _build_retail_summary(resolved, tables)
    return _build_generic_summary(resolved, tables)
