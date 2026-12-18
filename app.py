"""Streamlit BI & Multilingual (Hindi / Hinglish / English) Self-Correcting SQL Analyst."""

from __future__ import annotations

import html
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from data.seed_db import DEFAULT_DB_PATH, seed_database
from src.chart_studio import (
    build_category_hierarchy_chart,
    build_city_performance_chart,
    build_cumulative_revenue_chart,
    build_generic_csv_charts,
    build_payment_donut_chart,
    build_period_category_bar,
    build_period_category_heatmap,
    build_period_combo_chart,
    build_period_cumulative_chart,
    build_period_distribution_box,
    build_period_mom_growth_chart,
    build_period_summary_table,
    build_product_leaderboard_chart,
    build_query_chart,
    build_revenue_profit_trend,
    build_status_breakdown_chart,
    build_tier_category_heatmap,
    build_weekday_pattern_chart,
    get_analytical_categorical_columns,
    get_analytical_numeric_columns,
    is_multi_period_df,
    pick_default_metrics,
)
from src.dashboard_data import (
    compute_retail_kpis,
    format_inr,
    is_retail_india_schema,
    load_retail_fact_table,
    load_table_names,
    load_table_preview,
)
from src.llm_client import GroqClient
from src.schema_utils import inspect_sqlite_schema
from src.sql_agent import MultilingualSQLAgent
from src.upload_loader import (
    COMBINED_TABLE_NAME,
    MAX_UPLOAD_FILES,
    build_sqlite_from_uploads,
)

load_dotenv()

st.set_page_config(
    page_title="RetailPulse BI — Multilingual SQL & Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

if not DEFAULT_DB_PATH.exists():
    seed_database(DEFAULT_DB_PATH)

st.markdown(
    """
<style>
    /* Clean Enterprise BI Canvas */
    .stApp {
        background-color: #F8FAFC;
    }
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2rem;
        max-width: 1440px;
    }
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    /* Hero Landing Banner */
    .hero-banner {
        background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 60%, #2563EB 100%);
        color: #FFFFFF;
        padding: 2.1rem 2rem;
        border-radius: 16px;
        margin-bottom: 1.25rem;
        box-shadow: 0 10px 28px rgba(15, 23, 42, 0.12);
    }
    .hero-badge {
        display: inline-block;
        background: rgba(255, 255, 255, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.22);
        color: #E0F2FE;
        font-size: 0.76rem;
        font-weight: 600;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        padding: 0.25rem 0.65rem;
        border-radius: 999px;
        margin-bottom: 0.75rem;
    }
    .hero-banner h1 {
        margin: 0;
        font-size: 2rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        line-height: 1.2;
        color: #FFFFFF;
    }
    .hero-banner p {
        margin: 0.65rem 0 0 0;
        font-size: 1.02rem;
        line-height: 1.55;
        color: #CBD5E1;
        max-width: 820px;
    }

    /* Feature Highlights */
    .feature-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1.05rem 1.15rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        height: 100%;
    }
    .feature-card h4 {
        margin: 0 0 0.35rem 0;
        font-size: 0.98rem;
        font-weight: 700;
        color: #0F172A;
    }
    .feature-card p {
        margin: 0;
        font-size: 0.85rem;
        line-height: 1.45;
        color: #475569;
    }

    /* Action Card Heading */
    .action-kicker {
        font-size: 0.74rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #2563EB;
        margin-bottom: 0.25rem;
    }
    .action-title {
        font-size: 1.25rem;
        font-weight: 700;
        color: #0F172A;
        margin: 0 0 0.35rem 0;
    }
    .action-desc {
        font-size: 0.9rem;
        color: #475569;
        line-height: 1.5;
        margin-bottom: 0.85rem;
    }

    /* Header Banner */
    .bi-header {
        background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 65%, #2563EB 100%);
        color: #FFFFFF;
        padding: 1.15rem 1.5rem;
        border-radius: 12px;
        margin-bottom: 1rem;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.08);
    }
    .bi-header h1 {
        margin: 0;
        font-size: 1.55rem;
        font-weight: 700;
        letter-spacing: -0.01em;
        color: #FFFFFF;
    }
    .bi-header p {
        margin: 0.28rem 0 0 0;
        font-size: 0.92rem;
        color: #CBD5E1;
    }

    /* Power BI Style KPI Cards */
    .bi-card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 0.95rem 1.1rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
        height: 100%;
    }
    .bi-card:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 16px rgba(15, 23, 42, 0.07);
        border-color: #CBD5E1;
    }
    .bi-card-title {
        font-size: 0.74rem;
        font-weight: 600;
        color: #64748B;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 0.3rem;
    }
    .bi-card-value {
        font-size: 1.5rem;
        font-weight: 700;
        color: #0F172A;
        line-height: 1.2;
    }
    .bi-card-sub {
        font-size: 0.8rem;
        color: #64748B;
        margin-top: 0.3rem;
    }
    .bi-delta-pos {
        color: #10B981;
        font-weight: 600;
    }
    .bi-delta-neg {
        color: #EF4444;
        font-weight: 600;
    }
    .bi-delta-neu {
        color: #64748B;
        font-weight: 600;
    }

    /* Chart Card Title */
    .chart-title {
        font-size: 0.98rem;
        font-weight: 600;
        color: #0F172A;
        margin-bottom: 0.15rem;
    }
    .chart-subtitle {
        font-size: 0.8rem;
        color: #64748B;
        margin-bottom: 0.4rem;
    }

    /* Tabs Polish */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
        border-bottom: 1px solid #E2E8F0;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 0.5rem 1rem;
        font-weight: 600;
    }
</style>
""",
    unsafe_allow_html=True,
)


def _render_kpi_card(
    title: str,
    value: str,
    sub_text: str,
    delta_pct: float | None = None,
    invert_delta: bool = False,
) -> None:
    """Render an elevated Power BI style KPI metric card."""
    delta_html = ""
    if delta_pct is not None:
        is_up = delta_pct >= 0
        arrow = "↑" if is_up else "↓"
        good = (not is_up) if invert_delta else is_up
        css_cls = "bi-delta-pos" if good else "bi-delta-neg"
        delta_html = f'<span class="{css_cls}">{arrow} {delta_pct:+.1f}% MoM</span> · '

    st.markdown(
        f"""
        <div class="bi-card">
            <div class="bi-card-title">{html.escape(title)}</div>
            <div class="bi-card-value">{html.escape(value)}</div>
            <div class="bi-card-sub">{delta_html}{html.escape(sub_text)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=120, show_spinner=False)
def _cached_retail_fact(db_path_str: str, mtime: float) -> pd.DataFrame:
    _ = mtime
    return load_retail_fact_table(db_path_str)


@st.cache_data(ttl=120, show_spinner=False)
def _cached_schema_text(db_path_str: str, mtime: float) -> str:
    _ = mtime
    return inspect_sqlite_schema(db_path_str, sample_rows=3)


@st.cache_data(ttl=120, show_spinner=False)
def _cached_table_preview(
    db_path_str: str, mtime: float, table_name: str, limit: int | None = 500
):
    _ = mtime
    return load_table_preview(db_path_str, table_name, limit=limit)


def _format_compact_number(val: float) -> str:
    abs_val = abs(val)
    sign = "-" if val < 0 else ""
    if abs_val >= 1e7:
        return f"{sign}{abs_val / 1e7:.2f} Cr"
    if abs_val >= 1e5:
        return f"{sign}{abs_val / 1e5:.2f} L"
    if abs_val >= 1e3:
        return f"{sign}{abs_val:,.0f}"
    if float(val).is_integer():
        return f"{int(val):,}"
    return f"{val:,.2f}"


def _chart_header(title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="chart-title">{html.escape(title)}</div>'
        f'<div class="chart-subtitle">{html.escape(subtitle)}</div>',
        unsafe_allow_html=True,
    )


def _map_suggested_chart(suggested: str) -> str:
    mapping = {
        "bar": "Bar",
        "line": "Line",
        "pie": "Donut / Pie",
        "metric": "Table Only",
        "table": "Table Only",
    }
    return mapping.get(suggested.lower(), "Bar")


def _render_ai_result_studio(item: Dict[str, Any], key_prefix: str) -> None:
    """Render an interactive multi-chart studio for an AI SQL query result."""
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Detected Language", item["language"])
    m2.metric("Attempts Used", item["attempts_count"])
    m3.metric("Latency", f"{item['latency_ms']:.0f} ms")
    m4.metric("Total Tokens", item["total_tokens"])

    if not item["success"]:
        st.error(f"Could not complete query: {item['error']}")
    else:
        st.success(item["answer"])
        df: pd.DataFrame = item["df"]

        if df.empty:
            st.info("Query executed successfully and returned 0 rows.")
        elif len(df) == 1 and len(df.columns) == 1:
            col_name = df.columns[0]
            st.metric(label=col_name.replace("_", " ").title(), value=df.iloc[0, 0])
            with st.container(border=True):
                st.dataframe(df, width="stretch", hide_index=True)
        else:
            with st.container(border=True):
                _chart_header(
                    "Interactive Visualization Studio",
                    "Switch chart types or map axes dynamically — just like Power BI & Tableau",
                )
                chart_options = [
                    "Bar",
                    "Horizontal Bar",
                    "Line",
                    "Area",
                    "Donut / Pie",
                    "Scatter",
                    "Treemap",
                    "Histogram",
                    "Table Only",
                ]
                default_mode = _map_suggested_chart(item["chart_type"])
                if default_mode == "Table Only" and len(df.columns) >= 2:
                    num_cols = df.select_dtypes(include="number").columns.tolist()
                    if num_cols:
                        default_mode = "Bar"

                selected_chart = st.segmented_control(
                    "Chart Visual",
                    options=chart_options,
                    default=default_mode,
                    key=f"{key_prefix}_chart_mode",
                    label_visibility="collapsed",
                )
                if not selected_chart:
                    selected_chart = default_mode

                cols = list(df.columns)
                num_cols = df.select_dtypes(include="number").columns.tolist()
                default_x = cols[0]
                default_y = num_cols[0] if num_cols else (cols[1] if len(cols) > 1 else cols[0])

                left_ctrl, mid_ctrl, right_ctrl = st.columns(3)
                with left_ctrl:
                    x_col = st.selectbox(
                        "X / Category Axis",
                        options=cols,
                        index=cols.index(default_x),
                        key=f"{key_prefix}_x",
                    )
                with mid_ctrl:
                    y_col = st.selectbox(
                        "Y / Value Axis",
                        options=cols,
                        index=cols.index(default_y),
                        key=f"{key_prefix}_y",
                    )
                with right_ctrl:
                    color_options = ["None"] + cols
                    color_col = st.selectbox(
                        "Color / Legend",
                        options=color_options,
                        index=0,
                        key=f"{key_prefix}_color",
                    )

                fig = build_query_chart(df, selected_chart, x_col, y_col, color_col)
                left_viz, right_tbl = st.columns([1.25, 1])
                with left_viz:
                    if fig is not None:
                        st.plotly_chart(fig, width="stretch", key=f"{key_prefix}_plot")
                    else:
                        st.info("Showing tabular data (select a numeric Y axis to plot a chart).")

                with right_tbl:
                    st.dataframe(df, width="stretch", hide_index=True)
                    csv_bytes = df.to_csv(index=False).encode("utf-8")
                    st.download_button(
                        "Download Result CSV",
                        data=csv_bytes,
                        file_name="query_result.csv",
                        mime="text/csv",
                        key=f"{key_prefix}_dl",
                    )

        with st.expander("Executed SQL Query"):
            st.code(item["final_sql"], language="sql")

    with st.expander("Self-Correction & Execution Trace", expanded=not item["success"]):
        for trace in item["traces"]:
            status_label = "SUCCESS" if trace["success"] else "RETRY / FAILED"
            st.markdown(
                f"**Attempt {trace['attempt']} — {status_label}** ({trace['latency_ms']:.0f} ms)"
            )
            if trace["intent_mapping"]:
                st.caption(f"Mapping: {trace['intent_mapping']}")
            st.code(trace["sql"], language="sql")
            if trace["error"]:
                st.warning(trace["error"])


def _ingest_uploads(uploaded_files, combine_compatible: bool) -> bool:
    """Ingest uploaded CSV/Excel files into a temporary SQLite DB and store metadata."""
    upload_sig = (
        tuple((f.name, getattr(f, "size", 0)) for f in uploaded_files),
        combine_compatible,
    )
    tmp_upload_db = Path(tempfile.gettempdir()) / "uploaded_multi_analytics.db"
    if st.session_state.get("_upload_sig") != upload_sig or not tmp_upload_db.exists():
        try:
            summary = build_sqlite_from_uploads(
                uploaded_files,
                tmp_upload_db,
                combine_compatible=combine_compatible,
                max_files=MAX_UPLOAD_FILES,
            )
            st.session_state["_upload_sig"] = upload_sig
            st.session_state["_active_upload_db"] = str(tmp_upload_db)
            st.session_state["_upload_meta"] = {
                "file_count": summary.file_count,
                "table_count": len(summary.tables),
                "has_combined": summary.has_combined,
                "combined_rows": summary.combined_rows,
                "truncated_files": summary.truncated_files,
            }
            st.session_state["_upload_error"] = None
            return True
        except Exception as exc:
            st.session_state["_upload_error"] = str(exc)
            st.session_state["_upload_meta"] = None
            return False
    return st.session_state.get("_upload_error") is None


def _switch_mode(target_mode: str) -> None:
    """Switch workspace mode and reset AI chat history cleanly when changing datasets."""
    if st.session_state.get("app_mode") != target_mode:
        st.session_state["ai_history"] = []
    st.session_state["app_mode"] = target_mode


# ---------------------------------------------------------------------------
# Sidebar: Navigation + Data Source + Global BI Slicers (NO API key or model exposed)
# ---------------------------------------------------------------------------
st.session_state.setdefault("app_mode", "home")
app_mode: str = st.session_state["app_mode"]

with st.sidebar:
    st.markdown("### Navigation")
    nav_1, nav_2, nav_3 = st.columns(3)
    with nav_1:
        if st.button(
            "🏠 Home",
            width="stretch",
            type="primary" if app_mode == "home" else "secondary",
            key="nav_home",
        ):
            _switch_mode("home")
            st.rerun()
    with nav_2:
        if st.button(
            "🧪 Sample",
            width="stretch",
            type="primary" if app_mode == "sample" else "secondary",
            key="nav_sample",
        ):
            _switch_mode("sample")
            st.rerun()
    with nav_3:
        if st.button(
            "📁 Upload",
            width="stretch",
            type="primary" if app_mode == "upload" else "secondary",
            key="nav_upload",
        ):
            _switch_mode("upload")
            st.rerun()

    active_db: Path | None = None
    upload_meta: Dict[str, Any] | None = None

    if app_mode == "sample":
        active_db = DEFAULT_DB_PATH
        st.info("Active: **Retail India Sample DB** (240 orders · 4 tables)")
    elif app_mode == "upload":
        st.divider()
        st.markdown("### Upload Business Files")
        sidebar_combine = st.checkbox(
            "Combine matching files for Whole-Year analysis",
            value=bool(st.session_state.get("home_combine", True)),
            key="sidebar_combine",
            help="Automatically stacks compatible monthly files/sheets into `combined_reports`.",
        )
        sidebar_files = st.file_uploader(
            "Upload or replace CSV / Excel files (max 12)",
            type=["csv", "xlsx"],
            accept_multiple_files=True,
            key="sidebar_uploader",
            help="Upload up to 12 monthly CSV/Excel reports or multi-sheet Excel workbooks.",
        )
        if sidebar_files:
            _ingest_uploads(sidebar_files, sidebar_combine)

        if st.session_state.get("_upload_error"):
            st.error(f"Could not load files: {st.session_state['_upload_error']}")
        elif st.session_state.get("_active_upload_db") and st.session_state.get("_upload_meta"):
            cand_path = Path(st.session_state["_active_upload_db"])
            if cand_path.exists():
                active_db = cand_path
                upload_meta = st.session_state["_upload_meta"]
                if upload_meta["truncated_files"] > 0:
                    st.warning(
                        f"Maximum {MAX_UPLOAD_FILES} files allowed. Loaded the first {MAX_UPLOAD_FILES} files."
                    )
                if upload_meta["has_combined"]:
                    st.success(
                        f"Loaded {upload_meta['file_count']} file(s) ({upload_meta['table_count']} table(s)) "
                        f"into `{COMBINED_TABLE_NAME}` ({upload_meta['combined_rows']:,} rows)."
                    )
                else:
                    st.success(
                        f"Loaded {upload_meta['file_count']} file(s) into {upload_meta['table_count']} SQLite table(s)."
                    )

    db_mtime = active_db.stat().st_mtime if (active_db is not None and active_db.exists()) else 0.0
    is_retail = bool(active_db is not None and is_retail_india_schema(active_db))

    filtered_retail_df = pd.DataFrame()
    csv_raw_df = pd.DataFrame()
    filtered_csv_df = pd.DataFrame()
    selected_bi_table: str | None = None

    if app_mode != "home":
        st.divider()
        st.markdown("### Global BI Filters")

    if is_retail and active_db is not None:
        raw_retail_df = _cached_retail_fact(str(active_db), db_mtime)
        min_date = raw_retail_df["order_date"].min().date()
        max_date = raw_retail_df["order_date"].max().date()

        if st.button("Reset All Filters", width="stretch"):
            for k in (
                "flt_dates",
                "flt_status",
                "flt_categories",
                "flt_cities",
                "flt_tiers",
                "flt_payments",
            ):
                st.session_state.pop(k, None)
            st.rerun()

        date_selection = st.date_input(
            "Order Date Range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            key="flt_dates",
        )
        if isinstance(date_selection, (list, tuple)) and len(date_selection) == 2:
            start_d, end_d = date_selection[0], date_selection[1]
        elif isinstance(date_selection, (list, tuple)) and len(date_selection) == 1:
            start_d = end_d = date_selection[0]
        else:
            start_d = end_d = date_selection

        all_statuses = sorted(raw_retail_df["status"].unique().tolist())
        sel_statuses = st.multiselect(
            "Order Status",
            options=all_statuses,
            default=all_statuses,
            key="flt_status",
        )

        all_categories = sorted(raw_retail_df["category"].unique().tolist())
        sel_categories = st.multiselect(
            "Product Category",
            options=all_categories,
            default=all_categories,
            key="flt_categories",
        )

        all_cities = sorted(raw_retail_df["city"].unique().tolist())
        sel_cities = st.multiselect(
            "City",
            options=all_cities,
            default=all_cities,
            key="flt_cities",
        )

        all_tiers = [t for t in ["Platinum", "Gold", "Silver"] if t in raw_retail_df["customer_tier"].unique()]
        sel_tiers = st.multiselect(
            "Customer Tier",
            options=all_tiers,
            default=all_tiers,
            key="flt_tiers",
        )

        all_payments = sorted(raw_retail_df["payment_method"].unique().tolist())
        sel_payments = st.multiselect(
            "Payment Method",
            options=all_payments,
            default=all_payments,
            key="flt_payments",
        )

        mask = (
            (raw_retail_df["order_date"].dt.date >= start_d)
            & (raw_retail_df["order_date"].dt.date <= end_d)
            & (raw_retail_df["status"].isin(sel_statuses))
            & (raw_retail_df["category"].isin(sel_categories))
            & (raw_retail_df["city"].isin(sel_cities))
            & (raw_retail_df["customer_tier"].isin(sel_tiers))
            & (raw_retail_df["payment_method"].isin(sel_payments))
        )
        filtered_retail_df = raw_retail_df[mask].copy()
    elif active_db is not None:
        tables = load_table_names(active_db)
        if tables:
            ordered_tables = (
                [COMBINED_TABLE_NAME] + [t for t in tables if t != COMBINED_TABLE_NAME]
                if COMBINED_TABLE_NAME in tables
                else tables
            )
            selected_bi_table = st.selectbox(
                "Analyze Dataset / Period",
                options=ordered_tables,
                index=0,
                help="Select `combined_reports` for Whole-Year + Month-wise BI, or pick an individual file/sheet.",
            )
            csv_raw_df, _ = _cached_table_preview(
                str(active_db), db_mtime, selected_bi_table, limit=None
            )
            filtered_csv_df = csv_raw_df.copy()

            if "report_period" in csv_raw_df.columns and "period_order" in csv_raw_df.columns:
                ordered_periods = (
                    csv_raw_df[["period_order", "report_period"]]
                    .drop_duplicates()
                    .sort_values("period_order")["report_period"]
                    .tolist()
                )
                if len(ordered_periods) >= 2:
                    sel_periods = st.multiselect(
                        "Report Period / Month",
                        options=ordered_periods,
                        default=ordered_periods,
                        key="csv_flt_periods",
                    )
                    filtered_csv_df = filtered_csv_df[
                        filtered_csv_df["report_period"].isin(sel_periods)
                    ]

            cat_cols = [
                c
                for c in csv_raw_df.select_dtypes(include=["object", "category", "string"]).columns
                if c not in {"source_file", "report_period"}
                and 2 <= csv_raw_df[c].nunique(dropna=True) <= 20
            ][:3]
            for c in cat_cols:
                opts = sorted(csv_raw_df[c].dropna().astype(str).unique().tolist())
                chosen = st.multiselect(
                    c.replace("_", " ").title(),
                    options=opts,
                    default=opts,
                    key=f"csv_flt_{c}",
                )
                filtered_csv_df = filtered_csv_df[filtered_csv_df[c].astype(str).isin(chosen)]
    elif app_mode != "home":
        st.caption("Upload CSV or Excel files above to enable BI filters.")

    st.divider()
    st.markdown("### AI Agent Behavior")
    max_retries = st.slider("Self-Correction Max Retries", min_value=0, max_value=4, value=3)


# ---------------------------------------------------------------------------
# Landing / Home Experience vs Active Analytics Workspace
# ---------------------------------------------------------------------------
if app_mode == "home":
    st.markdown(
        """
        <div class="hero-banner">
            <div class="hero-badge">AI-Powered Business Intelligence · English · Hinglish · Hindi</div>
            <h1>Turn Your Spreadsheets Into Executive Business Insights</h1>
            <p>
                Upload your monthly CSV or Excel reports to automatically generate Power BI-style dashboards,
                track month-by-month &amp; whole-year growth, and ask questions about your business in plain
                English, Hinglish, or Hindi.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    f1, f2, f3 = st.columns(3)
    with f1:
        st.markdown(
            """
            <div class="feature-card">
                <h4>📊 Whole-Picture BI Dashboards</h4>
                <p>Interactive KPI cards, revenue &amp; profit combos, growth bars, heatmaps, and distribution charts built automatically.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with f2:
        st.markdown(
            """
            <div class="feature-card">
                <h4>📁 Up to 12 Monthly Reports Combined</h4>
                <p>Drop up to 12 CSV or Excel files (or multi-sheet workbooks) to analyze each month individually and the full year together.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with f3:
        st.markdown(
            """
            <div class="feature-card">
                <h4>💬 Multilingual AI SQL Analyst</h4>
                <p>Ask questions in English, Hinglish, or Hindi (Devanagari). Self-correcting SQL runs safely and visualizes every answer.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    act_left, act_right = st.columns([1.25, 1])
    with act_left:
        with st.container(border=True):
            st.markdown(
                """
                <div class="action-kicker">Your Own Data</div>
                <div class="action-title">Upload CSV or Excel to See Your Business Insights</div>
                <div class="action-desc">
                    Drop 1 to 12 monthly <code>.csv</code> or <code>.xlsx</code> files (or a multi-sheet workbook).
                    We automatically detect months, combine matching reports for whole-year totals, and launch your BI dashboard.
                </div>
                """,
                unsafe_allow_html=True,
            )
            home_combine = st.checkbox(
                "Combine matching files for Whole-Year analysis",
                value=True,
                key="home_combine",
            )
            home_files = st.file_uploader(
                "Select 1 to 12 CSV or Excel files",
                type=["csv", "xlsx"],
                accept_multiple_files=True,
                key="home_uploader",
            )
            if home_files:
                if _ingest_uploads(home_files, home_combine):
                    _switch_mode("upload")
                    st.rerun()
                elif st.session_state.get("_upload_error"):
                    st.error(f"Could not load files: {st.session_state['_upload_error']}")

            if (
                st.session_state.get("_active_upload_db")
                and Path(st.session_state["_active_upload_db"]).exists()
                and st.session_state.get("_upload_meta")
            ):
                prev_meta = st.session_state["_upload_meta"]
                if st.button(
                    f"Resume Previous Upload ({prev_meta['file_count']} file(s)) →",
                    width="stretch",
                    key="btn_resume_upload",
                ):
                    st.session_state["app_mode"] = "upload"
                    st.rerun()

    with act_right:
        with st.container(border=True):
            st.markdown(
                """
                <div class="action-kicker">Interactive Sandbox</div>
                <div class="action-title">Test With Our Sample Business Database</div>
                <div class="action-desc">
                    Want to explore how the system works first? Test every Power BI chart, filter, and multilingual
                    AI prompt on our built-in <strong>Retail India Database</strong> (240 realistic orders across 4 tables).
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.markdown(
                "- **Tables included:** `customers`, `products`, `orders`, `order_items`\n"
                "- **Try asking:** *\"Pichle 3 mahine mein kis category mein sabse zyada bikri hui?\"*\n"
                "- **Instant visuals:** Revenue trends, city bubbles, payment donuts & profit margins"
            )
            st.markdown("<div style='height: 0.45rem;'></div>", unsafe_allow_html=True)
            if st.button(
                "Explore Sample Database →",
                type="primary",
                width="stretch",
                key="btn_try_sample",
            ):
                _switch_mode("sample")
                st.rerun()

else:
    # -----------------------------------------------------------------------
    # Top Workspace Header + Quick Mode Switcher
    # -----------------------------------------------------------------------
    hdr_col, sw1_col, sw2_col = st.columns([4.2, 1, 1.15])
    with hdr_col:
        subtitle_txt = (
            "Exploring Built-in Retail India Sample Database (240 orders)"
            if app_mode == "sample"
            else (
                f"Analyzing {upload_meta['file_count']} uploaded file(s) · "
                f"{'Whole-Year + Month-Wise Ready' if upload_meta and upload_meta.get('has_combined') else 'Multi-Table SQL Ready'}"
                if upload_meta
                else "Upload 1 to 12 CSV or Excel files in the sidebar to begin"
            )
        )
        st.markdown(
            f"""
            <div class="bi-header" style="margin-bottom: 0.4rem;">
                <h1>RetailPulse BI &amp; Multilingual SQL Analyst</h1>
                <p>{html.escape(subtitle_txt)}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with sw1_col:
        st.markdown("<div style='height: 0.55rem;'></div>", unsafe_allow_html=True)
        if st.button("← Home", width="stretch", key="top_back_home"):
            _switch_mode("home")
            st.rerun()
    with sw2_col:
        st.markdown("<div style='height: 0.55rem;'></div>", unsafe_allow_html=True)
        if app_mode == "sample":
            if st.button("Upload Own Data", type="primary", width="stretch", key="top_go_upload"):
                _switch_mode("upload")
                st.rerun()
        else:
            if st.button("Try Sample DB", width="stretch", key="top_go_sample"):
                _switch_mode("sample")
                st.rerun()

    tab_bi, tab_ai, tab_data = st.tabs(
        [
            "📊 Executive BI Dashboard",
            "💬 Ask AI Analyst",
            "🗄️ Data & Schema Explorer",
        ]
    )

    # ---------------------------------------------------------------------------
    # TAB 1: Executive BI Dashboard
    # ---------------------------------------------------------------------------
    with tab_bi:
        if is_retail:
            if filtered_retail_df.empty:
                st.info(
                    "No records match the current sidebar filters. Try expanding the date range or clicking **Reset All Filters**."
                )
            else:
                kpis = compute_retail_kpis(filtered_retail_df)

                k1, k2, k3, k4, k5, k6 = st.columns(6)
                with k1:
                    _render_kpi_card(
                        "Total Revenue",
                        format_inr(kpis["revenue"]),
                        f"Completed: {format_inr(kpis['completed_revenue'])}",
                        delta_pct=kpis["rev_delta_pct"],
                    )
                with k2:
                    _render_kpi_card(
                        "Net Profit",
                        format_inr(kpis["profit"]),
                        f"Gross Margin: {kpis['margin_pct']:.1f}%",
                        delta_pct=kpis["profit_delta_pct"],
                    )
                with k3:
                    _render_kpi_card(
                        "Total Orders",
                        f"{kpis['total_orders']:,}",
                        f"Completed: {kpis['completed_orders']} ({kpis['completion_rate']:.0f}%)",
                        delta_pct=kpis["orders_delta_pct"],
                    )
                with k4:
                    _render_kpi_card(
                        "Avg Order Value",
                        format_inr(kpis["aov"]),
                        "Per unique order",
                    )
                with k5:
                    _render_kpi_card(
                        "Units & Customers",
                        f"{kpis['units_sold']:,} units",
                        f"{kpis['active_customers']} active buyers",
                    )
                with k6:
                    _render_kpi_card(
                        "Return / Cancel Rate",
                        f"{kpis['return_cancel_rate']:.1f}%",
                        "Share of non-completed orders",
                        invert_delta=True,
                    )

                st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

                bi_page = st.segmented_control(
                    "BI Report View",
                    options=[
                        "Overview (Full Picture)",
                        "Revenue & Products",
                        "Customers & Geography",
                        "Operations & Cadence",
                    ],
                    default="Overview (Full Picture)",
                    key="bi_report_page",
                    label_visibility="collapsed",
                )
                if not bi_page:
                    bi_page = "Overview (Full Picture)"

                if bi_page == "Overview (Full Picture)":
                    r1_left, r1_right = st.columns([1.35, 1])
                    with r1_left:
                        with st.container(border=True):
                            _chart_header(
                                "Monthly Revenue, Profit & Order Volume",
                                "Dual-axis performance trend across selected months",
                            )
                            st.plotly_chart(
                                build_revenue_profit_trend(filtered_retail_df),
                                width="stretch",
                                key="ov_trend",
                            )
                    with r1_right:
                        with st.container(border=True):
                            hdr_l, hdr_r = st.columns([1.3, 1])
                            with hdr_l:
                                _chart_header(
                                    "Category & Product Mix",
                                    "Interactive hierarchy colored by margin %",
                                )
                            with hdr_r:
                                hier_mode = st.segmented_control(
                                    "Hierarchy Style",
                                    options=["Treemap", "Sunburst"],
                                    default="Treemap",
                                    key="ov_hier_mode",
                                    label_visibility="collapsed",
                                )
                            st.plotly_chart(
                                build_category_hierarchy_chart(
                                    filtered_retail_df, mode=hier_mode or "Treemap"
                                ),
                                width="stretch",
                                key="ov_hier",
                            )

                    r2_left, r2_right = st.columns([1.25, 1])
                    with r2_left:
                        with st.container(border=True):
                            ch_l, ch_r = st.columns([1.3, 1])
                            with ch_l:
                                _chart_header(
                                    "City Revenue & Profitability",
                                    "Compare market size and profit efficiency across cities",
                                )
                            with ch_r:
                                city_mode = st.segmented_control(
                                    "City View",
                                    options=["Ranked Bar", "Bubble Matrix"],
                                    default="Ranked Bar",
                                    key="ov_city_mode",
                                    label_visibility="collapsed",
                                )
                            st.plotly_chart(
                                build_city_performance_chart(
                                    filtered_retail_df, view=city_mode or "Ranked Bar"
                                ),
                                width="stretch",
                                key="ov_city",
                            )
                    with r2_right:
                        with st.container(border=True):
                            _chart_header(
                                "Payment Method Distribution",
                                "Revenue share and order volume by payment mode",
                            )
                            st.plotly_chart(
                                build_payment_donut_chart(filtered_retail_df),
                                width="stretch",
                                key="ov_pay",
                            )

                    r3_left, r3_right = st.columns([1, 1.25])
                    with r3_left:
                        with st.container(border=True):
                            _chart_header(
                                "Order Fulfillment Funnel",
                                "Completed vs Returned vs Cancelled breakdown",
                            )
                            st.plotly_chart(
                                build_status_breakdown_chart(filtered_retail_df),
                                width="stretch",
                                key="ov_status",
                            )
                    with r3_right:
                        with st.container(border=True):
                            _chart_header(
                                "Customer Tier × Category Heatmap",
                                "Spending intensity across loyalty tiers and product categories",
                            )
                            st.plotly_chart(
                                build_tier_category_heatmap(filtered_retail_df),
                                width="stretch",
                                key="ov_heatmap",
                            )

                elif bi_page == "Revenue & Products":
                    rp1, rp2 = st.columns(2)
                    with rp1:
                        with st.container(border=True):
                            _chart_header(
                                "Monthly Revenue, Profit & Orders",
                                "Track top-line revenue alongside realized profit",
                            )
                            st.plotly_chart(
                                build_revenue_profit_trend(filtered_retail_df),
                                width="stretch",
                                key="rp_trend",
                            )
                    with rp2:
                        with st.container(border=True):
                            _chart_header(
                                "Cumulative Revenue & Profit Curve",
                                "Year-to-date growth trajectory over time",
                            )
                            st.plotly_chart(
                                build_cumulative_revenue_chart(filtered_retail_df),
                                width="stretch",
                                key="rp_cum",
                            )

                    rp3, rp4 = st.columns([1.15, 1])
                    with rp3:
                        with st.container(border=True):
                            _chart_header(
                                "Product Economics: Net Profit vs Cost",
                                "Stacked revenue composition for every SKU",
                            )
                            st.plotly_chart(
                                build_product_leaderboard_chart(filtered_retail_df),
                                width="stretch",
                                key="rp_prod",
                            )
                    with rp4:
                        with st.container(border=True):
                            _chart_header(
                                "Category Performance Matrix",
                                "Aggregated revenue, profit, margin, and unit volume",
                            )
                            cat_tbl = (
                                filtered_retail_df.groupby("category", as_index=False)
                                .agg(
                                    Orders=("order_id", "nunique"),
                                    Units=("quantity", "sum"),
                                    Revenue=("line_total", "sum"),
                                    Profit=("line_profit", "sum"),
                                )
                                .sort_values("Revenue", ascending=False)
                            )
                            cat_tbl["Margin %"] = (
                                cat_tbl["Profit"] / cat_tbl["Revenue"] * 100.0
                            ).round(1)
                            max_rev = float(cat_tbl["Revenue"].max()) if not cat_tbl.empty else 1.0
                            st.dataframe(
                                cat_tbl,
                                width="stretch",
                                hide_index=True,
                                column_config={
                                    "Revenue": st.column_config.ProgressColumn(
                                        "Revenue (₹)",
                                        format="₹%.0f",
                                        min_value=0,
                                        max_value=max_rev,
                                    ),
                                    "Profit": st.column_config.NumberColumn("Profit (₹)", format="₹%.0f"),
                                    "Margin %": st.column_config.NumberColumn("Margin %", format="%.1f%%"),
                                },
                            )

                elif bi_page == "Customers & Geography":
                    cg1, cg2 = st.columns(2)
                    with cg1:
                        with st.container(border=True):
                            _chart_header(
                                "City Revenue vs Margin Bubble Matrix",
                                "Bubble size indicates total unique orders",
                            )
                            st.plotly_chart(
                                build_city_performance_chart(
                                    filtered_retail_df, view="Bubble Matrix"
                                ),
                                width="stretch",
                                key="cg_bubble",
                            )
                    with cg2:
                        with st.container(border=True):
                            _chart_header(
                                "Customer Tier × Category Heatmap",
                                "Identify category affinity by loyalty segment",
                            )
                            st.plotly_chart(
                                build_tier_category_heatmap(filtered_retail_df),
                                width="stretch",
                                key="cg_heat",
                            )

                    with st.container(border=True):
                        _chart_header(
                            "Top Customers Leaderboard",
                            "Ranked by total spend, profit contribution, and order frequency",
                        )
                        cust_tbl = (
                            filtered_retail_df.groupby(
                                ["customer_name", "city", "customer_tier"], as_index=False
                            )
                            .agg(
                                Orders=("order_id", "nunique"),
                                Units=("quantity", "sum"),
                                Total_Spend=("line_total", "sum"),
                                Profit_Generated=("line_profit", "sum"),
                            )
                            .sort_values("Total_Spend", ascending=False)
                        )
                        max_spend = (
                            float(cust_tbl["Total_Spend"].max()) if not cust_tbl.empty else 1.0
                        )
                        st.dataframe(
                            cust_tbl,
                            width="stretch",
                            hide_index=True,
                            column_config={
                                "customer_name": "Customer",
                                "city": "City",
                                "customer_tier": "Tier",
                                "Total_Spend": st.column_config.ProgressColumn(
                                    "Total Spend (₹)",
                                    format="₹%.0f",
                                    min_value=0,
                                    max_value=max_spend,
                                ),
                                "Profit_Generated": st.column_config.NumberColumn(
                                    "Profit (₹)", format="₹%.0f"
                                ),
                            },
                        )

                else:  # Operations & Cadence
                    op1, op2 = st.columns(2)
                    with op1:
                        with st.container(border=True):
                            _chart_header(
                                "Order Status Funnel",
                                "Track conversion vs returns and cancellations",
                            )
                            st.plotly_chart(
                                build_status_breakdown_chart(filtered_retail_df),
                                width="stretch",
                                key="op_funnel",
                            )
                    with op2:
                        with st.container(border=True):
                            _chart_header(
                                "Payment Method Mix",
                                "Share of wallet across UPI, Cards, and COD",
                            )
                            st.plotly_chart(
                                build_payment_donut_chart(filtered_retail_df),
                                width="stretch",
                                key="op_pay",
                            )

                    op3, op4 = st.columns([1.2, 1])
                    with op3:
                        with st.container(border=True):
                            _chart_header(
                                "Day-of-Week Sales Cadence",
                                "Revenue and order volume across Monday–Sunday",
                            )
                            st.plotly_chart(
                                build_weekday_pattern_chart(filtered_retail_df),
                                width="stretch",
                                key="op_wd",
                            )
                    with op4:
                        with st.container(border=True):
                            _chart_header(
                                "Payment × Order Status Matrix",
                                "Order count and revenue by payment channel and outcome",
                            )
                            pay_stat = (
                                filtered_retail_df.groupby(
                                    ["payment_method", "status"], as_index=False
                                )
                                .agg(
                                    Orders=("order_id", "nunique"),
                                    Revenue=("line_total", "sum"),
                                )
                                .sort_values(["payment_method", "Orders"], ascending=[True, False])
                            )
                            st.dataframe(
                                pay_stat,
                                width="stretch",
                                hide_index=True,
                                column_config={
                                    "payment_method": "Payment Method",
                                    "status": "Status",
                                    "Revenue": st.column_config.NumberColumn(
                                        "Revenue (₹)", format="₹%.0f"
                                    ),
                                },
                            )

        elif active_db is None:
            st.info(
                "Upload **1 to 12 CSV or Excel (`.xlsx`) files** in the sidebar to launch your automated "
                "Month-Wise & Whole-Year BI Dashboard."
            )

        else:
            # BI Dashboard for Uploaded CSV / Excel (Whole-Year Consolidated or Single File)
            if filtered_csv_df.empty:
                st.info("Uploaded dataset has no rows matching the selected filters.")
            elif is_multi_period_df(filtered_csv_df):
                num_cols = get_analytical_numeric_columns(filtered_csv_df)
                cat_cols = get_analytical_categorical_columns(filtered_csv_df)
                def_primary, def_secondary, def_cat = pick_default_metrics(filtered_csv_df)

                if not num_cols:
                    st.warning(
                        "No numeric columns found for aggregation. Showing record counts by period."
                    )
                    period_counts = (
                        filtered_csv_df.groupby(["period_order", "report_period"], as_index=False)
                        .size()
                        .rename(columns={"size": "record_count"})
                        .sort_values("period_order")
                    )
                    st.dataframe(period_counts, width="stretch", hide_index=True)
                else:
                    ctrl1, ctrl2, ctrl3 = st.columns(3)
                    with ctrl1:
                        primary_metric = st.selectbox(
                            "Primary KPI Metric",
                            options=num_cols,
                            index=num_cols.index(def_primary) if def_primary in num_cols else 0,
                            key="yr_primary_metric",
                        )
                    with ctrl2:
                        sec_options = ["None"] + [c for c in num_cols if c != primary_metric]
                        sec_default = (
                            sec_options.index(def_secondary)
                            if def_secondary in sec_options
                            else 0
                        )
                        sec_choice = st.selectbox(
                            "Secondary Metric",
                            options=sec_options,
                            index=sec_default,
                            key="yr_secondary_metric",
                        )
                        secondary_metric = None if sec_choice == "None" else sec_choice
                    with ctrl3:
                        cat_options = ["None"] + cat_cols
                        cat_default = (
                            cat_options.index(def_cat) if def_cat in cat_options else 0
                        )
                        cat_choice = st.selectbox(
                            "Category / Segment",
                            options=cat_options,
                            index=cat_default,
                            key="yr_category_col",
                        )
                        category_col = None if cat_choice == "None" else cat_choice

                    summary_df = build_period_summary_table(
                        filtered_csv_df, primary_metric, secondary_metric
                    )
                    whole_year_primary = float(summary_df["primary_total"].sum())
                    avg_per_period = float(summary_df["primary_total"].mean())
                    peak_idx = summary_df["primary_total"].idxmax()
                    peak_period = str(summary_df.loc[peak_idx, "report_period"])
                    peak_val = float(summary_df.loc[peak_idx, "primary_total"])
                    latest_mom = summary_df["mom_growth_pct"].iloc[-1]
                    latest_mom_val = None if pd.isna(latest_mom) else float(latest_mom)

                    k1, k2, k3, k4, k5 = st.columns(5)
                    with k1:
                        _render_kpi_card(
                            "Periods / Files",
                            f"{len(summary_df)}",
                            f"{len(filtered_csv_df):,} combined rows",
                        )
                    with k2:
                        _render_kpi_card(
                            f"Total {primary_metric.replace('_', ' ').title()}",
                            _format_compact_number(whole_year_primary),
                            f"Avg/Period: {_format_compact_number(avg_per_period)}",
                            delta_pct=latest_mom_val,
                        )
                    with k3:
                        if secondary_metric and "secondary_total" in summary_df.columns:
                            sec_total = float(summary_df["secondary_total"].sum())
                            sec_avg = float(summary_df["secondary_total"].mean())
                            _render_kpi_card(
                                f"Total {secondary_metric.replace('_', ' ').title()}",
                                _format_compact_number(sec_total),
                                f"Avg/Period: {_format_compact_number(sec_avg)}",
                            )
                        else:
                            avg_row = float(filtered_csv_df[primary_metric].mean())
                            _render_kpi_card(
                                f"Avg {primary_metric.replace('_', ' ').title()} / Row",
                                _format_compact_number(avg_row),
                                "Across all periods",
                            )
                    with k4:
                        _render_kpi_card(
                            "Peak Period",
                            peak_period,
                            f"{primary_metric.replace('_', ' ').title()}: {_format_compact_number(peak_val)}",
                        )
                    with k5:
                        latest_period = str(summary_df["report_period"].iloc[-1])
                        latest_val = float(summary_df["primary_total"].iloc[-1])
                        _render_kpi_card(
                            f"Latest ({latest_period})",
                            _format_compact_number(latest_val),
                            f"Share: {summary_df['share_pct'].iloc[-1]:.1f}% of total",
                            delta_pct=latest_mom_val,
                        )

                    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

                    r1_l, r1_r = st.columns([1.25, 1])
                    with r1_l:
                        with st.container(border=True):
                            _chart_header(
                                "Month-by-Month Performance Trend",
                                f"{primary_metric.replace('_', ' ').title()} across all uploaded periods",
                            )
                            st.plotly_chart(
                                build_period_combo_chart(
                                    summary_df, primary_metric, secondary_metric
                                ),
                                width="stretch",
                                key="yr_combo",
                            )
                    with r1_r:
                        with st.container(border=True):
                            _chart_header(
                                "Whole-Year Cumulative Trajectory",
                                "Running year-to-date accumulation across periods",
                            )
                            st.plotly_chart(
                                build_period_cumulative_chart(
                                    summary_df, primary_metric, secondary_metric
                                ),
                                width="stretch",
                                key="yr_cum",
                            )

                    r2_l, r2_r = st.columns(2)
                    with r2_l:
                        with st.container(border=True):
                            _chart_header(
                                "Period-over-Period Growth (%)",
                                "Month-to-month percentage acceleration or dip",
                            )
                            st.plotly_chart(
                                build_period_mom_growth_chart(summary_df, primary_metric),
                                width="stretch",
                                key="yr_mom",
                            )
                    with r2_r:
                        with st.container(border=True):
                            if category_col:
                                _chart_header(
                                    f"Whole-Year {category_col.replace('_', ' ').title()} Contribution",
                                    f"Top segments ranked by total {primary_metric.replace('_', ' ')}",
                                )
                                st.plotly_chart(
                                    build_period_category_bar(
                                        filtered_csv_df, primary_metric, category_col
                                    ),
                                    width="stretch",
                                    key="yr_cat_bar",
                                )
                            else:
                                _chart_header(
                                    f"Period Distribution ({primary_metric.replace('_', ' ').title()})",
                                    "Spread and median comparison across periods",
                                )
                                st.plotly_chart(
                                    build_period_distribution_box(
                                        filtered_csv_df, primary_metric
                                    ),
                                    width="stretch",
                                    key="yr_box_fallback",
                                )

                    if category_col:
                        r3_l, r3_r = st.columns([1.15, 1])
                        with r3_l:
                            with st.container(border=True):
                                _chart_header(
                                    f"{category_col.replace('_', ' ').title()} × Period Heatmap",
                                    "Spot seasonal winners and category shifts over the year",
                                )
                                st.plotly_chart(
                                    build_period_category_heatmap(
                                        filtered_csv_df, primary_metric, category_col
                                    ),
                                    width="stretch",
                                    key="yr_cat_heat",
                                )
                        with r3_r:
                            with st.container(border=True):
                                _chart_header(
                                    f"Period Distribution ({primary_metric.replace('_', ' ').title()})",
                                    "Spread, median, and outliers per period",
                                )
                                st.plotly_chart(
                                    build_period_distribution_box(
                                        filtered_csv_df, primary_metric
                                    ),
                                    width="stretch",
                                    key="yr_box",
                                )

                    with st.container(border=True):
                        _chart_header(
                            "Month-Wise & Whole-Year Summary Table",
                            "Consolidated totals, period share, and MoM growth across all files",
                        )
                        disp_df = summary_df.drop(columns=["period_order"]).copy()
                        disp_df = disp_df.rename(
                            columns={
                                "report_period": "Period",
                                "records": "Records",
                                "primary_total": f"{primary_metric.replace('_', ' ').title()} Total",
                                "primary_avg": f"{primary_metric.replace('_', ' ').title()} Avg",
                                "share_pct": "Share %",
                                "mom_growth_pct": "MoM Growth %",
                                "cum_primary": f"YTD {primary_metric.replace('_', ' ').title()}",
                                "secondary_total": (
                                    f"{secondary_metric.replace('_', ' ').title()} Total"
                                    if secondary_metric
                                    else "Secondary Total"
                                ),
                                "cum_secondary": (
                                    f"YTD {secondary_metric.replace('_', ' ').title()}"
                                    if secondary_metric
                                    else "YTD Secondary"
                                ),
                            }
                        )
                        prim_col_label = f"{primary_metric.replace('_', ' ').title()} Total"
                        max_p = float(disp_df[prim_col_label].max()) if not disp_df.empty else 1.0
                        st.dataframe(
                            disp_df,
                            width="stretch",
                            hide_index=True,
                            column_config={
                                prim_col_label: st.column_config.ProgressColumn(
                                    prim_col_label,
                                    format="%.2f",
                                    min_value=0,
                                    max_value=max_p if max_p > 0 else 1.0,
                                ),
                                "Share %": st.column_config.NumberColumn("Share %", format="%.1f%%"),
                                "MoM Growth %": st.column_config.NumberColumn(
                                    "MoM Growth %", format="%+.1f%%"
                                ),
                            },
                        )
                        st.download_button(
                            "Download Whole-Year Summary CSV",
                            data=disp_df.to_csv(index=False).encode("utf-8"),
                            file_name="whole_year_summary.csv",
                            mime="text/csv",
                            key="dl_whole_year_summary",
                        )

            else:
                # Single-File / Single-Period BI Dashboard
                num_cols = filtered_csv_df.select_dtypes(include="number").columns.tolist()
                cat_cols = filtered_csv_df.select_dtypes(
                    include=["object", "category", "string"]
                ).columns.tolist()
                missing_cells = int(filtered_csv_df.isna().sum().sum())

                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    _render_kpi_card("Filtered Rows", f"{len(filtered_csv_df):,}", f"Of {len(csv_raw_df):,} total")
                with c2:
                    _render_kpi_card("Total Columns", f"{len(filtered_csv_df.columns)}", "Schema fields")
                with c3:
                    _render_kpi_card("Numeric / Categorical", f"{len(num_cols)} / {len(cat_cols)}", "Auto-detected types")
                with c4:
                    _render_kpi_card("Missing Values", f"{missing_cells:,}", "Across filtered table")

                st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

                charts = build_generic_csv_charts(filtered_csv_df)
                if not charts:
                    st.info("Not enough numeric or categorical columns to build automated charts.")
                else:
                    for idx in range(0, len(charts), 2):
                        cols = st.columns(2)
                        for offset in range(2):
                            if idx + offset < len(charts):
                                title, fig = charts[idx + offset]
                                with cols[offset]:
                                    with st.container(border=True):
                                        _chart_header(title, "Auto-generated BI visual")
                                        st.plotly_chart(fig, width="stretch", key=f"csv_chart_{idx + offset}")


    # ---------------------------------------------------------------------------
    # TAB 2: Ask AI Analyst (Multilingual English / Hinglish / Hindi)
    # ---------------------------------------------------------------------------
    with tab_ai:
        if "ai_history" not in st.session_state:
            st.session_state.ai_history = []
        if "query_input" not in st.session_state:
            st.session_state.query_input = ""

        if active_db is None:
            st.info(
                "Upload **1 to 12 CSV or Excel (`.xlsx`) files** in the sidebar to ask questions across your tables and combined whole-year data."
            )
        else:
            st.markdown("#### Ask Business Questions in English, Hinglish, or Hindi")
            st.caption("Quick sample prompts — click any chip to populate:")

            if is_retail:
                sample_prompts = [
                    "Which top 5 cities generated the highest completed sales revenue?",
                    "Pichle 3 mahine mein kis category mein sabse zyada completed bikri hui?",
                    "पूरे हुए ऑर्डर से सबसे ज़्यादा मुनाफा देने वाले टॉप 5 प्रोडक्ट कौन से हैं?",
                    "Payment method ke hisaab se kitne completed orders aur revenue aaye?",
                ]
            elif upload_meta and upload_meta.get("has_combined"):
                sample_prompts = [
                    f"Show month-wise totals ordered by period_order from {COMBINED_TABLE_NAME}",
                    f"Pure saal ({COMBINED_TABLE_NAME}) mein sabse zyada total kis report_period mein raha?",
                    f"{COMBINED_TABLE_NAME} में पूरे साल का कुल सारांश और हर महीने की तुलना दिखाओ",
                    "List all available tables and row counts using SQL",
                ]
            else:
                sample_prompts = [
                    "Show the top 10 rows and summary metrics from the dataset",
                    "Dataset mein sabse zyada values kis category mein hain?",
                    "पूरे डेटासेट में कुल रिकॉर्ड और मुख्य संख्याओं का सारांश दिखाओ",
                ]

            selected_sample = st.pills(
                "Sample Prompts",
                options=sample_prompts,
                selection_mode="single",
                key="sample_prompt_pills",
                label_visibility="collapsed",
            )
            if selected_sample and selected_sample != st.session_state.get("_last_pill"):
                st.session_state["_last_pill"] = selected_sample
                st.session_state.query_input = selected_sample

            q_col, btn_col, clr_col = st.columns([5, 1.15, 0.95])
            with q_col:
                question = st.text_input(
                    "Ask your question",
                    key="query_input",
                    placeholder="e.g., Pichle 3 mahine me sabse zyada sales kis city me hui?",
                    label_visibility="collapsed",
                )
            with btn_col:
                run_clicked = st.button("Run Analysis", type="primary", width="stretch")
            with clr_col:
                if st.button("Clear History", width="stretch"):
                    st.session_state.ai_history = []
                    st.rerun()

            if run_clicked and question.strip():
                if not os.getenv("GROQ_API_KEY", "").strip():
                    st.error("Server configuration error: GROQ_API_KEY is not set in the environment.")
                else:
                    with st.spinner("Translating intent, generating SQL, validating & executing..."):
                        try:
                            client = GroqClient()
                            agent = MultilingualSQLAgent(
                                db_path=active_db, llm=client, max_retries=max_retries
                            )
                            res = agent.run(question.strip(), summarize=True)
                            entry = {
                                "question": res.question,
                                "language": res.detected_language,
                                "success": res.success,
                                "final_sql": res.final_sql,
                                "df": pd.DataFrame(res.rows, columns=res.columns),
                                "chart_type": res.chart_type,
                                "answer": res.answer,
                                "attempts_count": len(res.attempts),
                                "latency_ms": res.total_latency_ms,
                                "total_tokens": res.total_tokens,
                                "error": res.error,
                                "traces": [
                                    {
                                        "attempt": t.attempt,
                                        "sql": t.sql,
                                        "intent_mapping": t.intent_mapping,
                                        "success": t.success,
                                        "latency_ms": t.latency_ms,
                                        "error": t.error,
                                    }
                                    for t in res.attempts
                                ],
                            }
                            st.session_state.ai_history.insert(0, entry)
                        except Exception as exc:
                            st.error(f"Execution failed: {exc}")

            if st.session_state.ai_history:
                latest = st.session_state.ai_history[0]
                st.markdown("---")
                st.markdown(f"##### Latest Result: *{latest['question']}*")
                _render_ai_result_studio(latest, key_prefix="ai_latest")

                if len(st.session_state.ai_history) > 1:
                    st.markdown("##### Previous Queries in Session")
                    for idx, past in enumerate(st.session_state.ai_history[1:], start=1):
                        with st.expander(f"{past['language']} · {past['question']}"):
                            _render_ai_result_studio(past, key_prefix=f"ai_hist_{idx}")
            else:
                st.info(
                    "Select a sample prompt above or ask your own question in English, Hinglish, or Hindi (Devanagari)."
                )


    # ---------------------------------------------------------------------------
    # TAB 3: Data & Schema Explorer
    # ---------------------------------------------------------------------------
    with tab_data:
        if active_db is None:
            st.info("Upload CSV or Excel files in the sidebar to inspect tables and schema.")
        else:
            tables = load_table_names(active_db)
            if not tables:
                st.warning("No tables found in the active database.")
            else:
                exp_l, exp_r = st.columns([1.2, 2])
                with exp_l:
                    chosen_table = st.selectbox("Select Table to Inspect", options=tables)
                preview_df, total_count = _cached_table_preview(
                    str(active_db), db_mtime, chosen_table, limit=500
                )
                with exp_r:
                    m_a, m_b, m_c = st.columns(3)
                    m_a.metric("Total Rows", f"{total_count:,}")
                    m_b.metric("Columns", f"{len(preview_df.columns)}")
                    m_c.metric("Showing", f"{len(preview_df):,} rows")

                with st.container(border=True):
                    _chart_header(
                        f"Table Preview: {chosen_table}",
                        "Sort, search, and inspect raw records",
                    )
                    st.dataframe(preview_df, width="stretch", hide_index=True)

                with st.expander("Full Database Schema & Glossary Context"):
                    st.code(_cached_schema_text(str(active_db), db_mtime), language="text")
