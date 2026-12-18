"""Data loading, filtering, and KPI computation helpers for the BI dashboard."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

RETAIL_CORE_TABLES = {"customers", "products", "orders", "order_items"}


def load_table_names(db_path: str | Path) -> List[str]:
    """Return all user table names present in the SQLite database."""
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()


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

    conn = sqlite3.connect(str(db_path))
    try:
        total_rows = int(
            conn.execute(f'SELECT COUNT(*) FROM "{table_name}";').fetchone()[0]
        )
        limit_clause = f" LIMIT {int(limit)}" if limit is not None else ""
        df = pd.read_sql_query(
            f'SELECT * FROM "{table_name}"{limit_clause};',
            conn,
        )
        return df, total_rows
    finally:
        conn.close()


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
    conn = sqlite3.connect(str(db_path))
    try:
        df = pd.read_sql_query(query, conn)
    finally:
        conn.close()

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
