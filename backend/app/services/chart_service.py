"""Power BI / Tableau style Plotly chart builders for business overview and AI queries."""

from __future__ import annotations

from typing import List, Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BI_PALETTE = [
    "#2563EB",  # Royal Blue
    "#0EA5E9",  # Sky Blue
    "#10B981",  # Emerald
    "#F59E0B",  # Amber
    "#8B5CF6",  # Violet
    "#EC4899",  # Rose
    "#14B8A6",  # Teal
    "#64748B",  # Slate
]

STATUS_COLORS = {
    "Completed": "#10B981",
    "Returned": "#F59E0B",
    "Cancelled": "#EF4444",
}

WEEKDAY_ORDER = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


def apply_bi_theme(
    fig: go.Figure,
    height: int = 360,
    show_legend: bool = True,
    xaxis_title: str = "",
    yaxis_title: str = "",
) -> go.Figure:
    """Apply clean Power BI / Tableau visual styling to any Plotly figure."""
    fig.update_layout(
        height=height,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", size=12, color="#334155"),
        margin=dict(t=28, b=24, l=16, r=16),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11, color="#475569"),
        ),
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor="#0F172A",
            font=dict(color="#F8FAFC", size=12),
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor="#E2E8F0",
        tickfont=dict(color="#475569", size=11),
        title_text=xaxis_title,
        title_font=dict(color="#64748B", size=11),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="#E2E8F0",
        zeroline=False,
        tickfont=dict(color="#475569", size=11),
        title_text=yaxis_title,
        title_font=dict(color="#64748B", size=11),
    )
    return fig


def build_revenue_profit_trend(df: pd.DataFrame) -> go.Figure:
    """Monthly Revenue bars, Profit line, and Order count overlay."""
    monthly = (
        df.sort_values("order_date")
        .groupby(["month", "month_label"], sort=True, as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            profit=("line_profit", "sum"),
            orders=("order_id", "nunique"),
        )
    )

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=monthly["month_label"],
            y=monthly["revenue"],
            name="Revenue (₹)",
            marker_color="#2563EB",
            opacity=0.88,
            hovertemplate="<b>%{x}</b><br>Revenue: ₹%{y:,.0f}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=monthly["month_label"],
            y=monthly["profit"],
            name="Profit (₹)",
            mode="lines+markers",
            line=dict(color="#10B981", width=3),
            marker=dict(size=7, color="#10B981"),
            hovertemplate="<b>%{x}</b><br>Profit: ₹%{y:,.0f}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=monthly["month_label"],
            y=monthly["orders"],
            name="Orders",
            mode="lines+markers",
            line=dict(color="#F59E0B", width=2, dash="dot"),
            marker=dict(size=6, color="#F59E0B"),
            hovertemplate="<b>%{x}</b><br>Orders: %{y}<extra></extra>",
        ),
        secondary_y=True,
    )

    apply_bi_theme(fig, height=370)
    fig.update_yaxes(title_text="Amount (₹)", secondary_y=False)
    fig.update_yaxes(title_text="Orders", showgrid=False, secondary_y=True)
    return fig


def build_cumulative_revenue_chart(df: pd.DataFrame) -> go.Figure:
    """Cumulative revenue and profit area progression over time."""
    daily = (
        df.groupby("order_date", as_index=False)
        .agg(revenue=("line_total", "sum"), profit=("line_profit", "sum"))
        .sort_values("order_date")
    )
    daily["cum_revenue"] = daily["revenue"].cumsum()
    daily["cum_profit"] = daily["profit"].cumsum()

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=daily["order_date"],
            y=daily["cum_revenue"],
            name="Cumulative Revenue",
            mode="lines",
            fill="tozeroy",
            fillcolor="rgba(37, 99, 235, 0.14)",
            line=dict(color="#2563EB", width=2.5),
            hovertemplate="<b>%{x|%d %b %Y}</b><br>Cum. Revenue: ₹%{y:,.0f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=daily["order_date"],
            y=daily["cum_profit"],
            name="Cumulative Profit",
            mode="lines",
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.16)",
            line=dict(color="#10B981", width=2.5),
            hovertemplate="<b>%{x|%d %b %Y}</b><br>Cum. Profit: ₹%{y:,.0f}<extra></extra>",
        )
    )
    return apply_bi_theme(fig, height=370, yaxis_title="Cumulative Value (₹)")


def build_category_hierarchy_chart(df: pd.DataFrame, mode: str = "Treemap") -> go.Figure:
    """Category -> Product revenue hierarchy rendered as Treemap or Sunburst."""
    grouped = (
        df.groupby(["category", "product_name"], as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            profit=("line_profit", "sum"),
            units=("quantity", "sum"),
        )
    )
    grouped["margin_pct"] = (
        (grouped["profit"] / grouped["revenue"] * 100.0).where(grouped["revenue"] > 0, 0.0)
    )

    if mode == "Sunburst":
        fig = px.sunburst(
            grouped,
            path=["category", "product_name"],
            values="revenue",
            color="margin_pct",
            color_continuous_scale="Tealgrn",
            custom_data=["profit", "units", "margin_pct"],
        )
    else:
        fig = px.treemap(
            grouped,
            path=["category", "product_name"],
            values="revenue",
            color="margin_pct",
            color_continuous_scale="Tealgrn",
            custom_data=["profit", "units", "margin_pct"],
        )

    fig.update_traces(
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Revenue: ₹%{value:,.0f}<br>"
            "Profit: ₹%{customdata[0]:,.0f}<br>"
            "Units: %{customdata[1]}<br>"
            "Margin: %{customdata[2]:.1f}%<extra></extra>"
        )
    )
    apply_bi_theme(fig, height=370, show_legend=False)
    fig.update_layout(coloraxis_colorbar=dict(title="Margin %", thickness=12))
    return fig


def build_city_performance_chart(df: pd.DataFrame, view: str = "Ranked Bar") -> go.Figure:
    """City performance as Ranked Revenue/Profit Bar or Revenue vs Margin Bubble."""
    city_df = (
        df.groupby(["city", "state"], as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            profit=("line_profit", "sum"),
            orders=("order_id", "nunique"),
            customers=("customer_id", "nunique"),
        )
    )
    city_df["margin_pct"] = (
        (city_df["profit"] / city_df["revenue"] * 100.0).where(city_df["revenue"] > 0, 0.0)
    )
    city_df = city_df.sort_values("revenue", ascending=True)

    if view == "Bubble Matrix":
        fig = px.scatter(
            city_df,
            x="revenue",
            y="margin_pct",
            size="orders",
            color="city",
            text="city",
            color_discrete_sequence=BI_PALETTE,
            hover_data={"state": True, "profit": ":,.0f", "orders": True, "customers": True},
        )
        fig.update_traces(textposition="top center", textfont=dict(size=11))
        return apply_bi_theme(
            fig,
            height=370,
            show_legend=False,
            xaxis_title="Revenue (₹)",
            yaxis_title="Profit Margin (%)",
        )

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=city_df["city"],
            x=city_df["revenue"],
            name="Revenue",
            orientation="h",
            marker_color="#2563EB",
            hovertemplate="<b>%{y}</b><br>Revenue: ₹%{x:,.0f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            y=city_df["city"],
            x=city_df["profit"],
            name="Profit",
            orientation="h",
            marker_color="#10B981",
            hovertemplate="<b>%{y}</b><br>Profit: ₹%{x:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(barmode="group")
    return apply_bi_theme(fig, height=370, xaxis_title="Amount (₹)")


def build_product_leaderboard_chart(df: pd.DataFrame) -> go.Figure:
    """Horizontal stacked bar breaking product revenue into Cost vs Net Profit."""
    prod = (
        df.groupby(["product_name", "category"], as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            cost=("line_cost", "sum"),
            profit=("line_profit", "sum"),
            units=("quantity", "sum"),
        )
        .sort_values("revenue", ascending=True)
    )

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=prod["product_name"],
            x=prod["profit"],
            name="Net Profit",
            orientation="h",
            marker_color="#10B981",
            hovertemplate="<b>%{y}</b><br>Profit: ₹%{x:,.0f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            y=prod["product_name"],
            x=prod["cost"],
            name="Product Cost",
            orientation="h",
            marker_color="#94A3B8",
            hovertemplate="<b>%{y}</b><br>Cost: ₹%{x:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(barmode="stack")
    return apply_bi_theme(fig, height=390, xaxis_title="Total Revenue = Profit + Cost (₹)")


def build_payment_donut_chart(df: pd.DataFrame) -> go.Figure:
    """Payment method revenue share Donut chart with total annotation."""
    pay = (
        df.groupby("payment_method", as_index=False)
        .agg(revenue=("line_total", "sum"), orders=("order_id", "nunique"))
        .sort_values("revenue", ascending=False)
    )
    fig = px.pie(
        pay,
        names="payment_method",
        values="revenue",
        hole=0.62,
        color_discrete_sequence=BI_PALETTE,
        custom_data=["orders"],
    )
    fig.update_traces(
        textposition="inside",
        textinfo="percent",
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Revenue: ₹%{value:,.0f} (%{percent})<br>"
            "Orders: %{customdata[0]}<extra></extra>"
        ),
    )
    apply_bi_theme(fig, height=340)
    fig.update_layout(
        legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5),
        annotations=[
            dict(
                text=f"<b>{pay['orders'].sum()}</b><br>Orders",
                x=0.5,
                y=0.5,
                font_size=14,
                showarrow=False,
                font=dict(color="#0F172A"),
            )
        ],
    )
    return fig


def build_status_breakdown_chart(df: pd.DataFrame) -> go.Figure:
    """Order status funnel / breakdown by order volume and revenue impact."""
    status_df = (
        df.groupby("status", as_index=False)
        .agg(orders=("order_id", "nunique"), revenue=("line_total", "sum"))
        .sort_values("orders", ascending=False)
    )
    colors = [STATUS_COLORS.get(s, "#64748B") for s in status_df["status"]]
    fig = go.Figure(
        go.Funnel(
            y=status_df["status"],
            x=status_df["orders"],
            textinfo="value+percent total",
            marker=dict(color=colors),
            customdata=status_df["revenue"],
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Orders: %{x}<br>"
                "Order Value: ₹%{customdata:,.0f}<extra></extra>"
            ),
        )
    )
    return apply_bi_theme(fig, height=340, show_legend=False)


def build_tier_category_heatmap(df: pd.DataFrame) -> go.Figure:
    """2D Heatmap of Revenue across Customer Tier and Product Category."""
    pivot = (
        df.pivot_table(
            index="customer_tier",
            columns="category",
            values="line_total",
            aggfunc="sum",
        )
        .fillna(0.0)
    )
    tier_order = [t for t in ["Platinum", "Gold", "Silver"] if t in pivot.index]
    if tier_order:
        pivot = pivot.loc[tier_order]

    fig = px.imshow(
        pivot,
        text_auto=",.0f",
        aspect="auto",
        color_continuous_scale="Blues",
        labels=dict(x="Category", y="Customer Tier", color="Revenue (₹)"),
    )
    fig.update_traces(
        hovertemplate="<b>%{y} × %{x}</b><br>Revenue: ₹%{z:,.0f}<extra></extra>"
    )
    apply_bi_theme(fig, height=340, show_legend=False)
    fig.update_xaxes(side="bottom")
    fig.update_yaxes(showgrid=False)
    return fig


def build_weekday_pattern_chart(df: pd.DataFrame) -> go.Figure:
    """Day-of-week sales and order cadence bar chart."""
    wd = (
        df.groupby("weekday", as_index=False)
        .agg(revenue=("line_total", "sum"), orders=("order_id", "nunique"))
    )
    wd["weekday"] = pd.Categorical(wd["weekday"], categories=WEEKDAY_ORDER, ordered=True)
    wd = wd.sort_values("weekday")

    fig = px.bar(
        wd,
        x="weekday",
        y="revenue",
        color="orders",
        color_continuous_scale="Blues",
        hover_data={"orders": True, "revenue": ":,.0f"},
    )
    fig.update_traces(
        hovertemplate="<b>%{x}</b><br>Revenue: ₹%{y:,.0f}<br>Orders: %{marker.color}<extra></extra>"
    )
    apply_bi_theme(fig, height=340, show_legend=False, yaxis_title="Revenue (₹)")
    fig.update_layout(coloraxis_colorbar=dict(title="Orders", thickness=12))
    return fig


def build_generic_csv_charts(df: pd.DataFrame) -> List[tuple[str, go.Figure]]:
    """Generate a multi-chart BI suite automatically for any uploaded CSV dataframe."""
    charts: List[tuple[str, go.Figure]] = []
    if df.empty:
        return charts

    num_cols = df.select_dtypes(include="number").columns.tolist()
    cat_cols = [
        c
        for c in df.select_dtypes(include=["object", "category", "string"]).columns
        if 2 <= df[c].nunique(dropna=True) <= 20
    ]

    # Detect date-like column
    date_col: Optional[str] = None
    for col in df.columns:
        if any(k in col.lower() for k in ("date", "time", "month", "year")):
            parsed = pd.to_datetime(df[col], errors="coerce")
            if parsed.notna().sum() >= max(3, int(len(df) * 0.5)):
                date_col = col
                break

    if date_col and num_cols:
        ts_df = df.copy()
        ts_df["_parsed_date"] = pd.to_datetime(ts_df[date_col], errors="coerce")
        ts_df = ts_df.dropna(subset=["_parsed_date"]).sort_values("_parsed_date")
        primary_num = num_cols[0]
        grouped_ts = ts_df.groupby("_parsed_date", as_index=False)[primary_num].sum()
        fig_ts = px.area(
            grouped_ts,
            x="_parsed_date",
            y=primary_num,
            color_discrete_sequence=["#2563EB"],
        )
        charts.append(
            (
                f"{primary_num.replace('_', ' ').title()} Trend Over Time",
                apply_bi_theme(fig_ts, height=340, show_legend=False, yaxis_title=primary_num),
            )
        )

    if cat_cols and num_cols:
        cat_col, val_col = cat_cols[0], num_cols[0]
        agg_df = (
            df.groupby(cat_col, as_index=False)[val_col]
            .sum()
            .sort_values(val_col, ascending=False)
            .head(12)
        )
        fig_bar = px.bar(
            agg_df,
            x=cat_col,
            y=val_col,
            color=cat_col,
            color_discrete_sequence=BI_PALETTE,
        )
        charts.append(
            (
                f"{val_col.replace('_', ' ').title()} by {cat_col.replace('_', ' ').title()}",
                apply_bi_theme(fig_bar, height=340, show_legend=False, yaxis_title=val_col),
            )
        )

        fig_donut = px.pie(
            agg_df.head(8),
            names=cat_col,
            values=val_col,
            hole=0.6,
            color_discrete_sequence=BI_PALETTE,
        )
        charts.append(
            (
                f"Share by {cat_col.replace('_', ' ').title()}",
                apply_bi_theme(fig_donut, height=340),
            )
        )
    elif cat_cols:
        cat_col = cat_cols[0]
        counts = df[cat_col].value_counts().head(12).reset_index()
        counts.columns = [cat_col, "count"]
        fig_cnt = px.bar(
            counts,
            x=cat_col,
            y="count",
            color=cat_col,
            color_discrete_sequence=BI_PALETTE,
        )
        charts.append(
            (
                f"Record Distribution by {cat_col.replace('_', ' ').title()}",
                apply_bi_theme(fig_cnt, height=340, show_legend=False, yaxis_title="Count"),
            )
        )

    if num_cols:
        dist_col = num_cols[0]
        fig_hist = px.histogram(
            df,
            x=dist_col,
            nbins=25,
            color_discrete_sequence=["#0EA5E9"],
            marginal="box",
        )
        charts.append(
            (
                f"Distribution of {dist_col.replace('_', ' ').title()}",
                apply_bi_theme(fig_hist, height=340, show_legend=False, xaxis_title=dist_col),
            )
        )

    if len(num_cols) >= 2:
        corr = df[num_cols[:8]].corr(numeric_only=True)
        fig_corr = px.imshow(
            corr,
            text_auto=".2f",
            color_continuous_scale="RdBu_r",
            zmin=-1,
            zmax=1,
        )
        charts.append(
            (
                "Numeric Correlation Matrix",
                apply_bi_theme(fig_corr, height=340, show_legend=False),
            )
        )

        fig_scatter = px.scatter(
            df,
            x=num_cols[0],
            y=num_cols[1],
            color=cat_cols[0] if cat_cols else None,
            color_discrete_sequence=BI_PALETTE,
        )
        charts.append(
            (
                f"{num_cols[1].replace('_', ' ').title()} vs {num_cols[0].replace('_', ' ').title()}",
                apply_bi_theme(
                    fig_scatter,
                    height=340,
                    xaxis_title=num_cols[0],
                    yaxis_title=num_cols[1],
                ),
            )
        )

    return charts


def build_query_chart(
    df: pd.DataFrame,
    chart_mode: str,
    x_col: str,
    y_col: str,
    color_col: Optional[str] = None,
) -> Optional[go.Figure]:
    """Build an interactive Plotly figure for an AI SQL query result."""
    if df.empty or chart_mode == "Table Only":
        return None

    color_arg = None if (not color_col or color_col == "None") else color_col
    y_is_num = pd.api.types.is_numeric_dtype(df[y_col]) if y_col in df.columns else False

    if chart_mode == "Histogram":
        target_col = y_col if y_is_num else x_col
        fig = px.histogram(
            df,
            x=target_col,
            color=color_arg,
            color_discrete_sequence=BI_PALETTE,
            marginal="box",
        )
        return apply_bi_theme(fig, height=380, xaxis_title=target_col, yaxis_title="Count")

    if not y_is_num:
        return None

    if chart_mode == "Horizontal Bar":
        fig = px.bar(
            df,
            x=y_col,
            y=x_col,
            orientation="h",
            color=color_arg,
            color_discrete_sequence=BI_PALETTE,
        )
        fig.update_yaxes(autorange="reversed")
        return apply_bi_theme(fig, height=380, xaxis_title=y_col, yaxis_title=x_col)

    if chart_mode == "Line":
        fig = px.line(
            df,
            x=x_col,
            y=y_col,
            color=color_arg,
            markers=True,
            color_discrete_sequence=BI_PALETTE,
        )
        return apply_bi_theme(fig, height=380, xaxis_title=x_col, yaxis_title=y_col)

    if chart_mode == "Area":
        fig = px.area(
            df,
            x=x_col,
            y=y_col,
            color=color_arg,
            color_discrete_sequence=BI_PALETTE,
        )
        return apply_bi_theme(fig, height=380, xaxis_title=x_col, yaxis_title=y_col)

    if chart_mode == "Donut / Pie":
        fig = px.pie(
            df,
            names=x_col,
            values=y_col,
            hole=0.58,
            color_discrete_sequence=BI_PALETTE,
        )
        fig.update_traces(textposition="inside", textinfo="percent+label")
        return apply_bi_theme(fig, height=380)

    if chart_mode == "Scatter":
        fig = px.scatter(
            df,
            x=x_col,
            y=y_col,
            color=color_arg,
            size=y_col if (df[y_col] >= 0).all() else None,
            color_discrete_sequence=BI_PALETTE,
        )
        return apply_bi_theme(fig, height=380, xaxis_title=x_col, yaxis_title=y_col)

    if chart_mode == "Treemap":
        path_cols = [x_col] if not color_arg or color_arg == x_col else [color_arg, x_col]
        clean_df = df[df[y_col] > 0].copy()
        if clean_df.empty:
            return None
        fig = px.treemap(
            clean_df,
            path=path_cols,
            values=y_col,
            color_discrete_sequence=BI_PALETTE,
        )
        return apply_bi_theme(fig, height=380, show_legend=False)

    # Default: Bar
    fig = px.bar(
        df,
        x=x_col,
        y=y_col,
        color=color_arg,
        color_discrete_sequence=BI_PALETTE,
    )
    return apply_bi_theme(fig, height=380, xaxis_title=x_col, yaxis_title=y_col)


# ---------------------------------------------------------------------------
# Multi-File / Whole-Year BI Helpers & Charts
# ---------------------------------------------------------------------------

_PRIMARY_HINTS = ("revenue", "sales", "amount", "turnover", "total", "income", "gmv", "value")
_SECONDARY_HINTS = ("profit", "margin", "net", "quantity", "qty", "units", "orders", "cost")
_META_PERIOD_COLS = {"source_file", "report_period", "period_order"}


def is_multi_period_df(df: pd.DataFrame) -> bool:
    """Return True when dataframe has consolidated multi-period metadata."""
    return (
        "report_period" in df.columns
        and "period_order" in df.columns
        and df["report_period"].nunique(dropna=True) >= 2
    )


def get_analytical_numeric_columns(df: pd.DataFrame) -> List[str]:
    """Return numeric columns suitable for aggregation (excluding period_order & IDs)."""
    cols = []
    for c in df.select_dtypes(include="number").columns:
        cl = c.lower()
        if c == "period_order" or cl == "id" or cl.endswith("_id"):
            continue
        cols.append(c)
    if not cols:
        cols = [c for c in df.select_dtypes(include="number").columns if c != "period_order"]
    return cols


def get_analytical_categorical_columns(df: pd.DataFrame) -> List[str]:
    """Return categorical text columns suitable for grouping (excluding file metadata)."""
    return [
        c
        for c in df.select_dtypes(include=["object", "category", "string"]).columns
        if c not in _META_PERIOD_COLS and 2 <= df[c].nunique(dropna=True) <= 25
    ]


def pick_default_metrics(
    df: pd.DataFrame,
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Heuristically choose primary metric, secondary metric, and category column."""
    num_cols = get_analytical_numeric_columns(df)
    cat_cols = get_analytical_categorical_columns(df)

    def _pick_by_hints(candidates: List[str], hints: tuple[str, ...], exclude: Optional[str] = None) -> Optional[str]:
        pool = [c for c in candidates if c != exclude]
        for hint in hints:
            for col in pool:
                if hint in col.lower():
                    return col
        return pool[0] if pool else None

    primary = _pick_by_hints(num_cols, _PRIMARY_HINTS)
    secondary = _pick_by_hints(num_cols, _SECONDARY_HINTS, exclude=primary)
    category = cat_cols[0] if cat_cols else None
    return primary, secondary, category


def build_period_summary_table(
    df: pd.DataFrame,
    primary_metric: str,
    secondary_metric: Optional[str] = None,
) -> pd.DataFrame:
    """Aggregate records chronologically by report_period for month-wise & yearly analysis."""
    agg_spec: dict[str, tuple[str, str]] = {
        "records": (primary_metric, "count"),
        "primary_total": (primary_metric, "sum"),
        "primary_avg": (primary_metric, "mean"),
    }
    if secondary_metric and secondary_metric in df.columns and secondary_metric != primary_metric:
        agg_spec["secondary_total"] = (secondary_metric, "sum")

    summary = (
        df.groupby(["period_order", "report_period"], as_index=False)
        .agg(**agg_spec)
        .sort_values("period_order", kind="stable")
        .reset_index(drop=True)
    )
    total_primary = float(summary["primary_total"].sum())
    summary["share_pct"] = (
        (summary["primary_total"] / total_primary * 100.0) if total_primary != 0 else 0.0
    )
    summary["mom_growth_pct"] = summary["primary_total"].pct_change() * 100.0
    summary["cum_primary"] = summary["primary_total"].cumsum()
    if "secondary_total" in summary.columns:
        summary["cum_secondary"] = summary["secondary_total"].cumsum()
    return summary


def build_period_combo_chart(
    summary_df: pd.DataFrame,
    primary_metric: str,
    secondary_metric: Optional[str] = None,
) -> go.Figure:
    """Month-by-month bar chart for primary metric with secondary trend or record count line."""
    has_sec = (
        secondary_metric is not None
        and "secondary_total" in summary_df.columns
        and secondary_metric != primary_metric
    )
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    primary_label = primary_metric.replace("_", " ").title()

    fig.add_trace(
        go.Bar(
            x=summary_df["report_period"],
            y=summary_df["primary_total"],
            name=primary_label,
            marker_color="#2563EB",
            opacity=0.88,
            hovertemplate=f"<b>%{{x}}</b><br>{primary_label}: %{{y:,.2f}}<extra></extra>",
        ),
        secondary_y=False,
    )

    if has_sec and secondary_metric:
        sec_label = secondary_metric.replace("_", " ").title()
        fig.add_trace(
            go.Scatter(
                x=summary_df["report_period"],
                y=summary_df["secondary_total"],
                name=sec_label,
                mode="lines+markers",
                line=dict(color="#10B981", width=3),
                marker=dict(size=7, color="#10B981"),
                hovertemplate=f"<b>%{{x}}</b><br>{sec_label}: %{{y:,.2f}}<extra></extra>",
            ),
            secondary_y=True,
        )
        sec_axis_title = sec_label
    else:
        fig.add_trace(
            go.Scatter(
                x=summary_df["report_period"],
                y=summary_df["records"],
                name="Record Count",
                mode="lines+markers",
                line=dict(color="#F59E0B", width=2.5, dash="dot"),
                marker=dict(size=6, color="#F59E0B"),
                hovertemplate="<b>%{x}</b><br>Records: %{y}<extra></extra>",
            ),
            secondary_y=True,
        )
        sec_axis_title = "Records"

    apply_bi_theme(fig, height=370)
    fig.update_yaxes(title_text=primary_label, secondary_y=False)
    fig.update_yaxes(title_text=sec_axis_title, showgrid=False, secondary_y=True)
    return fig


def build_period_cumulative_chart(
    summary_df: pd.DataFrame,
    primary_metric: str,
    secondary_metric: Optional[str] = None,
) -> go.Figure:
    """Whole-year cumulative progression curve across periods."""
    primary_label = primary_metric.replace("_", " ").title()
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=summary_df["report_period"],
            y=summary_df["cum_primary"],
            name=f"Cumulative {primary_label}",
            mode="lines+markers",
            fill="tozeroy",
            fillcolor="rgba(37, 99, 235, 0.14)",
            line=dict(color="#2563EB", width=2.8),
            hovertemplate=f"<b>%{{x}}</b><br>YTD {primary_label}: %{{y:,.2f}}<extra></extra>",
        )
    )
    if secondary_metric and "cum_secondary" in summary_df.columns:
        sec_label = secondary_metric.replace("_", " ").title()
        fig.add_trace(
            go.Scatter(
                x=summary_df["report_period"],
                y=summary_df["cum_secondary"],
                name=f"Cumulative {sec_label}",
                mode="lines+markers",
                fill="tozeroy",
                fillcolor="rgba(16, 185, 129, 0.14)",
                line=dict(color="#10B981", width=2.5),
                hovertemplate=f"<b>%{{x}}</b><br>YTD {sec_label}: %{{y:,.2f}}<extra></extra>",
            )
        )
    return apply_bi_theme(fig, height=370, yaxis_title="Cumulative Total")


def build_period_mom_growth_chart(
    summary_df: pd.DataFrame,
    primary_metric: str,
) -> go.Figure:
    """Period-over-Period % growth diverging bar chart."""
    growth_df = summary_df.dropna(subset=["mom_growth_pct"]).copy()
    if growth_df.empty:
        return apply_bi_theme(go.Figure(), height=340, show_legend=False)

    colors = ["#10B981" if v >= 0 else "#EF4444" for v in growth_df["mom_growth_pct"]]
    fig = go.Figure(
        go.Bar(
            x=growth_df["report_period"],
            y=growth_df["mom_growth_pct"],
            marker_color=colors,
            text=[f"{v:+.1f}%" for v in growth_df["mom_growth_pct"]],
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Period Growth: %{y:+.2f}%<extra></extra>",
        )
    )
    fig.add_hline(y=0, line_width=1, line_color="#94A3B8")
    return apply_bi_theme(
        fig,
        height=350,
        show_legend=False,
        yaxis_title=f"{primary_metric.replace('_', ' ').title()} Growth (%)",
    )


def build_period_category_heatmap(
    df: pd.DataFrame,
    primary_metric: str,
    category_col: str,
) -> go.Figure:
    """Heatmap of Category × Period sorted chronologically."""
    ordered_periods = (
        df[["period_order", "report_period"]]
        .drop_duplicates()
        .sort_values("period_order")["report_period"]
        .tolist()
    )
    top_cats = (
        df.groupby(category_col)[primary_metric]
        .sum()
        .sort_values(ascending=False)
        .head(12)
        .index.tolist()
    )
    sub = df[df[category_col].isin(top_cats)]
    pivot = sub.pivot_table(
        index=category_col,
        columns="report_period",
        values=primary_metric,
        aggfunc="sum",
    ).fillna(0.0)
    pivot = pivot.reindex(columns=[p for p in ordered_periods if p in pivot.columns])

    fig = px.imshow(
        pivot,
        text_auto=",.0f",
        aspect="auto",
        color_continuous_scale="Blues",
        labels=dict(
            x="Period",
            y=category_col.replace("_", " ").title(),
            color=primary_metric.replace("_", " ").title(),
        ),
    )
    fig.update_traces(
        hovertemplate="<b>%{y} · %{x}</b><br>Total: %{z:,.2f}<extra></extra>"
    )
    apply_bi_theme(fig, height=360, show_legend=False)
    fig.update_yaxes(showgrid=False)
    return fig


def build_period_category_bar(
    df: pd.DataFrame,
    primary_metric: str,
    category_col: str,
) -> go.Figure:
    """Whole-year category contribution bar chart."""
    agg = (
        df.groupby(category_col, as_index=False)[primary_metric]
        .sum()
        .sort_values(primary_metric, ascending=True)
        .tail(12)
    )
    fig = px.bar(
        agg,
        x=primary_metric,
        y=category_col,
        orientation="h",
        color=category_col,
        color_discrete_sequence=BI_PALETTE,
    )
    return apply_bi_theme(
        fig,
        height=360,
        show_legend=False,
        xaxis_title=primary_metric.replace("_", " ").title(),
        yaxis_title="",
    )


def build_period_distribution_box(df: pd.DataFrame, primary_metric: str) -> go.Figure:
    """Transaction distribution box plot across periods in chronological order."""
    ordered_periods = (
        df[["period_order", "report_period"]]
        .drop_duplicates()
        .sort_values("period_order")["report_period"]
        .tolist()
    )
    fig = px.box(
        df,
        x="report_period",
        y=primary_metric,
        color="report_period",
        category_orders={"report_period": ordered_periods},
        color_discrete_sequence=BI_PALETTE,
    )
    return apply_bi_theme(
        fig,
        height=350,
        show_legend=False,
        yaxis_title=primary_metric.replace("_", " ").title(),
    )


def build_chart_recommendation(
    columns: List[str],
    rows: List[tuple],
    suggested_chart_type: str = "table",
) -> dict:
    """Return JSON-serializable visualization metadata derived from actual query results."""
    base_options = [
        "bar",
        "horizontal_bar",
        "line",
        "area",
        "pie",
        "scatter",
        "treemap",
        "histogram",
        "table",
    ]
    if not columns or not rows:
        return {
            "recommended_type": "table",
            "available_types": ["table"],
            "x_axis": None,
            "y_axis": None,
            "color_axis": None,
            "numeric_columns": [],
            "categorical_columns": [],
            "is_single_metric": False,
        }

    if len(rows) == 1 and len(columns) == 1:
        val = rows[0][0]
        is_num = isinstance(val, (int, float)) and not isinstance(val, bool)
        return {
            "recommended_type": "metric",
            "available_types": ["metric", "table"],
            "x_axis": columns[0],
            "y_axis": columns[0],
            "color_axis": None,
            "numeric_columns": [columns[0]] if is_num else [],
            "categorical_columns": [] if is_num else [columns[0]],
            "is_single_metric": True,
        }

    df = pd.DataFrame(rows, columns=columns)
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    categorical_cols = [c for c in columns if c not in numeric_cols]

    default_x = columns[0]
    default_y = numeric_cols[0] if numeric_cols else (columns[1] if len(columns) > 1 else columns[0])

    valid_recommended = {"bar", "line", "pie", "metric", "table"}
    recommended = suggested_chart_type.lower() if suggested_chart_type else "table"
    if recommended not in valid_recommended:
        recommended = "table"
    if not numeric_cols:
        recommended = "table"
        available = ["table"]
    else:
        if recommended == "table" and len(columns) >= 2:
            recommended = "bar"
        available = base_options

    return {
        "recommended_type": recommended,
        "available_types": available,
        "x_axis": default_x,
        "y_axis": default_y,
        "color_axis": None,
        "numeric_columns": numeric_cols,
        "categorical_columns": categorical_cols,
        "is_single_metric": False,
    }
