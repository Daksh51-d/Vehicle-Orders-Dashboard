
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Vehicle Orders | Sales Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================
# CUSTOM DESIGN
# ============================================================

st.markdown("""
<style>

.stApp {
    background: linear-gradient(
        115deg,
        #1597a7 0%,
        #176f9a 43%,
        #29236f 100%
    );
}

[data-testid="stHeader"] {
    background: transparent;
}

[data-testid="stSidebar"] {
    background: #142d59;
}

h1, h2, h3, h4, p, label, span {
    color: white;
}

.kpi {
    background: rgba(255,255,255,.10);
    border: 2px solid rgba(220,235,255,.65);
    border-radius: 18px;
    padding: 15px;
    min-height: 110px;
}

.kpi-label {
    font-size: 15px;
    color: #e8f4ff;
}

.kpi-value {
    font-size: 27px;
    font-weight: 750;
    color: white;
    margin-top: 8px;
}

.insight {
    background: rgba(255,255,255,.12);
    border-left: 5px solid #f5c84c;
    border-radius: 8px;
    padding: 12px;
    margin: 8px 0;
    color: white;
}

[data-testid="stDataFrame"] {
    border: 1px solid rgba(255,255,255,.25);
    border-radius: 10px;
}

.js-plotly-plot {
    width: 100%;
}

</style>
""", unsafe_allow_html=True)


PALETTE = [
    "#8874d1",
    "#26c0c5",
    "#f0b94c",
    "#e66e9a",
    "#4c9ee0",
    "#e88745",
    "#80c58b"
]


# ============================================================
# DATA LOADING
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def locate_file(candidates):

    for folder in (DATA_DIR, BASE_DIR):

        for name in candidates:

            path = folder / name

            if path.exists():
                return path

    return None


def load_sales_data(uploaded_file=None):

    if uploaded_file is not None:

        if uploaded_file.name.lower().endswith(".csv"):
            raw = pd.read_csv(uploaded_file)
        else:
            raw = pd.read_excel(uploaded_file)

        return raw, "Uploaded file"

    sales_path = locate_file([
        "Vehicle Orders.csv",
        "VehicleOrders.csv",
        "Vehicle_Orders.csv"
    ])

    if sales_path is None:

        sales_path = locate_file([
            "VehicleOrders.xlsx",
            "Vehicle Orders.xlsx",
            "Vehicle_Orders.xlsx"
        ])

    if sales_path is None:
        return None, None

    if sales_path.suffix.lower() == ".csv":

        raw = pd.read_csv(sales_path)

    else:

        raw = pd.read_excel(sales_path)

    return raw, str(sales_path)


# ============================================================
# DATA CLEANING
# ============================================================

def prepare_data(raw):

    required = [
        "ORDERNUMBER",
        "QUANTITYORDERED",
        "PRICEEACH",
        "ORDERDATETIME",
        "PRODUCTLINE",
        "CITY",
        "COUNTRY",
        "CONTACTLASTNAME",
        "CONTACTFIRSTNAME",
        "DEALSIZE"
    ]

    missing = [
        c for c in required if c not in raw.columns
    ]

    if missing:

        raise ValueError(
            "Missing required columns: " + ", ".join(missing)
        )

    df = raw.copy()

    df["ORDERDATETIME"] = pd.to_datetime(
        df["ORDERDATETIME"],
        errors="coerce"
    )

    if "DELIVERYDATETIME" in df.columns:

        df["DELIVERYDATETIME"] = pd.to_datetime(
            df["DELIVERYDATETIME"],
            errors="coerce"
        )

    df["QUANTITYORDERED"] = pd.to_numeric(
        df["QUANTITYORDERED"],
        errors="coerce"
    )

    df["PRICEEACH"] = pd.to_numeric(
        df["PRICEEACH"],
        errors="coerce"
    )

    df["Revenue"] = (
        df["QUANTITYORDERED"] * df["PRICEEACH"]
    )

    df["Customer"] = (
        df["CONTACTFIRSTNAME"].fillna("").astype(str).str.strip()
        + " "
        + df["CONTACTLASTNAME"].fillna("").astype(str).str.strip()
    ).str.strip()

    df["Customer"] = df["Customer"].replace(
        "", "Unknown"
    )

    df["CONTACTLASTNAME"] = (
        df["CONTACTLASTNAME"]
        .fillna("Unknown")
        .astype(str)
    )

    for col in [
        "COUNTRY",
        "CITY",
        "PRODUCTLINE",
        "DEALSIZE",
        "STATUS"
    ]:

        if col in df.columns:

            df[col] = (
                df[col]
                .fillna("Unknown")
                .astype(str)
            )

    if "STATUS" not in df.columns:

        df["STATUS"] = "Unknown"

    df = df.dropna(subset=["Revenue"])

    df = df[df["Revenue"] >= 0].copy()

    # State / Province mapping

    mapping_path = locate_file([
        "city_state_mapping.csv",
        "City_State_Mapping.csv"
    ])

    if mapping_path:

        mapping = pd.read_csv(mapping_path)

        if {
            "CITY",
            "STATE/PROVINCE"
        }.issubset(mapping.columns):

            mapping = mapping.drop_duplicates("CITY")

            df = df.merge(
                mapping,
                on="CITY",
                how="left"
            )

        else:

            df["STATE/PROVINCE"] = "Unknown"

    elif "STATE/PROVINCE" not in df.columns:

        if "STATE" in df.columns:

            df["STATE/PROVINCE"] = df["STATE"]

        else:

            df["STATE/PROVINCE"] = "Unknown"

    df["STATE/PROVINCE"] = (
        df["STATE/PROVINCE"]
        .fillna("Unknown")
        .astype(str)
    )

    df["Year"] = df["ORDERDATETIME"].dt.year

    df["Quarter"] = (
        df["ORDERDATETIME"]
        .dt.to_period("Q")
        .astype(str)
    )

    df["Month"] = (
        df["ORDERDATETIME"]
        .dt.to_period("M")
        .astype(str)
    )

    return df


# ============================================================
# FORMATTING FUNCTIONS
# ============================================================

# Currency displayed in whole dollars, without decimals.

def money(value):

    return f"${value:,.0f}"


def show_kpi(label, value):

    st.markdown(
        f"""
        <div class="kpi">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
        </div>
        """,
        unsafe_allow_html=True
    )


# ============================================================
# CHART DESIGN
# ============================================================

def chart_theme(fig, height=430):

    fig.update_layout(

        template="plotly_dark",

        height=height,

        paper_bgcolor="rgba(0,0,0,0)",

        plot_bgcolor="rgba(0,0,0,0)",

        margin=dict(
            l=30,
            r=115,
            t=65,
            b=65
        ),

        font=dict(
            color="white",
            size=12
        ),

        legend_title_font_color="white",

        uniformtext_minsize=10,

        uniformtext_mode="hide"

    )

    fig.update_xaxes(
        automargin=True
    )

    fig.update_yaxes(
        automargin=True
    )

    return fig


def add_insight(message):

    st.markdown(
        f'<div class="insight">{message}</div>',
        unsafe_allow_html=True
    )


# ============================================================
# BUSINESS INSIGHTS
# ============================================================

def build_insights(df):

    if df.empty:
        return []

    total = df["Revenue"].sum()

    insights = []

    country = (
        df.groupby("COUNTRY")["Revenue"]
        .sum()
        .sort_values(ascending=False)
    )

    product = (
        df.groupby("PRODUCTLINE")["Revenue"]
        .sum()
        .sort_values(ascending=False)
    )

    customer = (
        df.groupby("CONTACTLASTNAME")["Revenue"]
        .sum()
        .sort_values(ascending=False)
    )

    deal = (
        df.groupby("DEALSIZE")["Revenue"]
        .sum()
        .sort_values(ascending=False)
    )

    if not country.empty:

        insights.append(
            f"**Highest-revenue country:** {country.index[0]} "
            f"generated {money(country.iloc[0])}, "
            f"or {country.iloc[0] / total:.1%} of revenue."
        )

    if not product.empty:

        insights.append(
            f"**Best-performing product line:** {product.index[0]} "
            f"generated {money(product.iloc[0])}, "
            f"or {product.iloc[0] / total:.1%} of revenue."
        )

    if not customer.empty:

        insights.append(
            f"**Top customer surname:** {customer.index[0]} "
            f"contributed {money(customer.iloc[0])}."
        )

    if not deal.empty:

        insights.append(
            f"**Largest deal-size contribution:** {deal.index[0]} "
            f"deals contributed {money(deal.iloc[0])}."
        )

    dated = df.dropna(subset=["ORDERDATETIME"])

    if not dated.empty:

        yearly = dated.groupby("Year")["Revenue"].sum()

        insights.append(
            f"**Best sales year:** {int(yearly.idxmax())}, "
            f"with revenue of {money(yearly.max())}."
        )

    return insights


# ============================================================
# HEADER
# ============================================================

st.title("🚗 VEHICLE ORDERS | SALES ANALYTICS")

st.caption(
    "Interactive sales, product, customer and geographic performance dashboard"
)


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.title("📊 Dashboard Controls")

    st.caption("Vehicle Orders Sales Analytics")

    uploaded = st.file_uploader(
        "Upload Sales Dataset",
        type=["csv", "xlsx", "xls"]
    )


# ============================================================
# LOAD DATA
# ============================================================

try:

    raw, source_name = load_sales_data(uploaded)

    if raw is None:

        st.error("Sales dataset not found.")

        st.info(
            "Place VehicleOrders.xlsx or VehicleOrders.csv "
            "inside the data folder next to app.py."
        )

        st.stop()

    df = prepare_data(raw)

except Exception as exc:

    st.error(f"Could not load dataset: {exc}")

    st.stop()


# ============================================================
# GLOBAL FILTERS
# ============================================================

with st.sidebar:

    st.success(f"Data loaded: {len(df):,} rows")

    st.caption(f"Source: {source_name}")

    st.divider()

    st.subheader("Global Filters")

    country_options = sorted(
        df["COUNTRY"].dropna().unique()
    )

    selected_countries = st.multiselect(
        "Country",
        country_options,
        default=country_options
    )

    product_options = sorted(
        df["PRODUCTLINE"].dropna().unique()
    )

    selected_products = st.multiselect(
        "Product Line",
        product_options,
        default=product_options
    )

    deal_options = sorted(
        df["DEALSIZE"].dropna().unique()
    )

    selected_deals = st.multiselect(
        "Deal Size",
        deal_options,
        default=deal_options
    )

    status_options = sorted(
        df["STATUS"].dropna().unique()
    )

    selected_status = st.multiselect(
        "Order Status",
        status_options,
        default=status_options
    )

    valid_dates = df["ORDERDATETIME"].dropna()

    if not valid_dates.empty:

        date_min = valid_dates.min().date()

        date_max = valid_dates.max().date()

        date_range = st.date_input(
            "Order Date Range",
            value=(date_min, date_max),
            min_value=date_min,
            max_value=date_max
        )

    else:

        date_range = None


# ============================================================
# APPLY FILTERS
# ============================================================

filtered = df[
    df["COUNTRY"].isin(selected_countries)
    & df["PRODUCTLINE"].isin(selected_products)
    & df["DEALSIZE"].isin(selected_deals)
    & df["STATUS"].isin(selected_status)
].copy()


if date_range and isinstance(date_range, (tuple, list)) and len(date_range) == 2:

    start_date = pd.Timestamp(date_range[0])

    end_date = (
        pd.Timestamp(date_range[1])
        + pd.Timedelta(days=1)
        - pd.Timedelta(microseconds=1)
    )

    filtered = filtered[
        filtered["ORDERDATETIME"].between(
            start_date,
            end_date
        )
        | filtered["ORDERDATETIME"].isna()
    ]


if filtered.empty:

    st.warning(
        "No records match the selected filters. Change your filters."
    )

    st.stop()


# ============================================================
# MAIN CALCULATIONS
# ============================================================

total_revenue = filtered["Revenue"].sum()

total_quantity = filtered["QUANTITYORDERED"].sum()

total_orders = filtered["ORDERNUMBER"].nunique()

average_order_value = (
    total_revenue / total_orders
    if total_orders else 0
)

total_customers = filtered["Customer"].nunique()


# ============================================================
# DASHBOARD TABS
# ============================================================

tabs = st.tabs([

    "Sales Overview",

    "Product & Deal Size Analysis",

    "Geographic Sales Analysis",

    "Order & Customer Analysis",

    "Geographic Sales Based on Country"

])


# ============================================================
# 1. SALES OVERVIEW
# ============================================================

with tabs[0]:

    st.subheader("Sales Overview")

    cols = st.columns(5)

    metrics = [

        ("Total Revenue", money(total_revenue)),

        ("Quantity Sold", f"{total_quantity:,.0f}"),

        ("Total Orders", f"{total_orders:,}"),

        ("Average Order Value", money(average_order_value)),

        ("Customers", f"{total_customers:,}")

    ]

    for col, (label, value) in zip(cols, metrics):

        with col:

            show_kpi(label, value)


    dated = filtered.dropna(
        subset=["ORDERDATETIME"]
    )


    # Quarterly Revenue Trend

    if not dated.empty:

        quarterly = (
            dated.groupby("Quarter", as_index=False)["Revenue"]
            .sum()
        )

        fig = px.area(
            quarterly,
            x="Quarter",
            y="Revenue",
            title="Quarterly Revenue Trend",
            markers=True
        )

        fig.update_traces(
            line_color="#a18aff",
            fillcolor="rgba(137,116,209,.28)"
        )

        fig.update_yaxes(
            tickprefix="$",
            tickformat=",.0f"
        )

        st.plotly_chart(
            chart_theme(fig, 400),
            use_container_width=True
        )


    left, right = st.columns(2)


    # Revenue by Product Line

    with left:

        line_revenue = (
            filtered.groupby("PRODUCTLINE", as_index=False)["Revenue"]
            .sum()
            .sort_values("Revenue", ascending=True)
        )

        fig = px.bar(
            line_revenue,
            x="Revenue",
            y="PRODUCTLINE",
            orientation="h",
            text="Revenue",
            title="Revenue by Product Line",
            color="PRODUCTLINE",
            color_discrete_sequence=PALETTE
        )

        fig.update_traces(
            texttemplate="$%{x:,.0f}",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            showlegend=False,
            yaxis_title="",
            xaxis_title="Revenue",
            margin=dict(l=20, r=125, t=65, b=50)
        )

        fig.update_xaxes(
            tickprefix="$",
            tickformat=",.0f"
        )

        st.plotly_chart(
            chart_theme(fig, 420),
            use_container_width=True
        )


    # Revenue by Deal Size

    with right:

        deal_revenue = (
            filtered.groupby("DEALSIZE", as_index=False)["Revenue"]
            .sum()
        )

        fig = px.pie(
            deal_revenue,
            names="DEALSIZE",
            values="Revenue",
            hole=.58,
            title="Revenue Contribution by Deal Size",
            color_discrete_sequence=PALETTE
        )

        fig.update_traces(
            textposition="outside",
            texttemplate="%{label}<br>%{percent}"
        )

        st.plotly_chart(
            chart_theme(fig, 420),
            use_container_width=True
        )


    # Business Insights

    st.subheader("Business Insights")

    for insight in build_insights(filtered):

        add_insight(insight)


    with st.expander("Sales Summary by Year"):

        if not dated.empty:

            yearly_summary = (
                dated.groupby("Year")
                .agg(
                    Revenue=("Revenue", "sum"),
                    Quantity_Sold=("QUANTITYORDERED", "sum"),
                    Orders=("ORDERNUMBER", "nunique")
                )
                .reset_index()
            )

            st.dataframe(
                yearly_summary.style.format({
                    "Revenue": "${:,.0f}",
                    "Quantity_Sold": "{:,.0f}"
                }),
                use_container_width=True,
                hide_index=True
            )


# ============================================================
# 2. PRODUCT & DEAL SIZE ANALYSIS
# ============================================================

with tabs[1]:

    st.subheader("Product & Deal Size Analysis")

    a, b = st.columns(2)

    with a:

        show_kpi(
            "Revenue",
            money(total_revenue)
        )

    with b:

        show_kpi(
            "Quantity Sold",
            f"{total_quantity:,.0f}"
        )


    pleft, pright = st.columns(2)


    product_revenue = (
        filtered.groupby("PRODUCTLINE", as_index=False)["Revenue"]
        .sum()
    )

    top5 = (
        product_revenue
        .nlargest(5, "Revenue")
        .sort_values("Revenue")
    )


    # TOP 5 PRODUCT REVENUE

    with pleft:

        fig = px.bar(
            top5,
            x="Revenue",
            y="PRODUCTLINE",
            orientation="h",
            text="Revenue",
            title="Revenue by Product Line — Top 5",
            color="PRODUCTLINE",
            color_discrete_sequence=PALETTE
        )

        fig.update_traces(
            texttemplate="$%{x:,.0f}",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            showlegend=False,
            yaxis_title="",
            margin=dict(l=20, r=145, t=65, b=55)
        )

        fig.update_xaxes(
            tickprefix="$",
            tickformat="~s"
        )

        st.plotly_chart(
            chart_theme(fig, 440),
            use_container_width=True
        )


    # QUANTITY BY PRODUCT LINE

    product_quantity = (
        filtered.groupby("PRODUCTLINE", as_index=False)["QUANTITYORDERED"]
        .sum()
        .sort_values("QUANTITYORDERED", ascending=False)
    )

    with pright:

        fig = px.bar(
            product_quantity,
            x="PRODUCTLINE",
            y="QUANTITYORDERED",
            text="QUANTITYORDERED",
            title="Quantity Sold by Product Line",
            color="PRODUCTLINE",
            color_discrete_sequence=PALETTE
        )

        fig.update_traces(
            texttemplate="%{y:,.0f}",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            showlegend=False,
            xaxis_title="",
            yaxis_title="Quantity Sold",
            margin=dict(l=35, r=35, t=65, b=105)
        )

        fig.update_xaxes(
            tickangle=-30,
            automargin=True
        )

        st.plotly_chart(
            chart_theme(fig, 440),
            use_container_width=True
        )


    # PRODUCT LINE AND DEAL SIZE TABLE

    st.markdown("#### Revenue by Product Line and Deal Size")

    product_deal = pd.pivot_table(
        filtered,
        index="PRODUCTLINE",
        columns="DEALSIZE",
        values="Revenue",
        aggfunc="sum",
        fill_value=0,
        margins=True,
        margins_name="Total"
    )

    st.dataframe(
        product_deal.style.format("${:,.0f}"),
        use_container_width=True
    )


    left, right = st.columns(2)


    # Revenue by Deal Size

    with left:

        deal_table = (
            filtered.groupby("DEALSIZE", as_index=False)["Revenue"]
            .sum()
        )

        fig = px.bar(
            deal_table,
            x="DEALSIZE",
            y="Revenue",
            text="Revenue",
            title="Revenue by Deal Size",
            color="DEALSIZE",
            color_discrete_sequence=PALETTE
        )

        fig.update_traces(
            texttemplate="$%{y:,.0f}",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            showlegend=False,
            margin=dict(l=35, r=45, t=65, b=55)
        )

        fig.update_yaxes(
            tickprefix="$",
            tickformat="~s"
        )

        st.plotly_chart(
            chart_theme(fig, 380),
            use_container_width=True
        )


    # Revenue Gauge

    with right:

        max_gauge = max(total_revenue, 1)

        fig = go.Figure(
            go.Indicator(
                mode="gauge+number",
                value=total_revenue,
                number={
                    "prefix": "$",
                    "valueformat": ",.0f"
                },
                title={
                    "text": "Total Revenue"
                },
                gauge={
                    "axis": {
                        "range": [0, max_gauge * 1.15]
                    },
                    "bar": {
                        "color": "#9c82e8"
                    },
                    "steps": [
                        {
                            "range": [0, max_gauge * .5],
                            "color": "#245b80"
                        },
                        {
                            "range": [
                                max_gauge * .5,
                                max_gauge
                            ],
                            "color": "#347fa0"
                        }
                    ]
                }
            )
        )

        st.plotly_chart(
            chart_theme(fig, 380),
            use_container_width=True
        )


    # Product Insights

    st.subheader("Product Line Insights")

    if not product_revenue.empty:

        best_product = (
            product_revenue
            .sort_values("Revenue", ascending=False)
            .iloc[0]
        )

        most_qty = (
            product_quantity
            .sort_values("QUANTITYORDERED", ascending=False)
            .iloc[0]
        )

        add_insight(
            f"**Highest revenue product line:** "
            f"{best_product['PRODUCTLINE']} — "
            f"{money(best_product['Revenue'])}."
        )

        add_insight(
            f"**Highest quantity product line:** "
            f"{most_qty['PRODUCTLINE']} — "
            f"{most_qty['QUANTITYORDERED']:,.0f} units."
        )


# ============================================================
# 3. GEOGRAPHIC SALES ANALYSIS
# ============================================================

with tabs[2]:

    st.subheader("Geographic Sales Analysis")

    gl, gr = st.columns(2)


    country_revenue = (
        filtered.groupby("COUNTRY", as_index=False)["Revenue"]
        .sum()
        .sort_values("Revenue", ascending=False)
    )

    country_quantity = (
        filtered.groupby("COUNTRY", as_index=False)["QUANTITYORDERED"]
        .sum()
        .sort_values("QUANTITYORDERED", ascending=False)
    )


    # REVENUE BY COUNTRY

    with gl:

        chart_data = (
            country_revenue
            .head(15)
            .sort_values("Revenue")
        )

        fig = px.bar(
            chart_data,
            x="Revenue",
            y="COUNTRY",
            orientation="h",
            text="Revenue",
            title="Revenue by Country",
            color="Revenue",
            color_continuous_scale="Purples"
        )

        fig.update_traces(
            texttemplate="$%{x:,.0f}",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            coloraxis_showscale=False,
            yaxis_title="",
            margin=dict(l=30, r=145, t=65, b=50)
        )

        fig.update_xaxes(
            tickprefix="$",
            tickformat="~s"
        )

        st.plotly_chart(
            chart_theme(fig, 500),
            use_container_width=True
        )


    # QUANTITY SOLD BY COUNTRY

    with gr:

        chart_data = (
            country_quantity
            .head(15)
            .sort_values("QUANTITYORDERED")
        )

        fig = px.bar(
            chart_data,
            x="QUANTITYORDERED",
            y="COUNTRY",
            orientation="h",
            text="QUANTITYORDERED",
            title="Quantity Sold by Country",
            color="QUANTITYORDERED",
            color_continuous_scale="Teal"
        )

        fig.update_traces(
            texttemplate="%{x:,.0f}",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            coloraxis_showscale=False,
            yaxis_title="",
            margin=dict(l=30, r=100, t=65, b=50)
        )

        st.plotly_chart(
            chart_theme(fig, 500),
            use_container_width=True
        )


    # COUNTRY REVENUE BY DEAL SIZE

    st.markdown("#### Country Revenue by Deal Size")

    country_deal = pd.pivot_table(
        filtered,
        index="COUNTRY",
        columns="DEALSIZE",
        values="Revenue",
        aggfunc="sum",
        fill_value=0,
        margins=True,
        margins_name="Total"
    )

    st.dataframe(
        country_deal.style.format("${:,.0f}"),
        use_container_width=True
    )


    # COUNTRY PERFORMANCE DETAILS

    st.markdown("#### Country Performance Details")

    country_details = (
        filtered.groupby("COUNTRY")
        .agg(
            Revenue=("Revenue", "sum"),
            Quantity_Sold=("QUANTITYORDERED", "sum"),
            Orders=("ORDERNUMBER", "nunique"),
            Customers=("Customer", "nunique")
        )
        .reset_index()
        .sort_values("Revenue", ascending=False)
    )

    st.dataframe(
        country_details.style.format({
            "Revenue": "${:,.0f}",
            "Quantity_Sold": "{:,.0f}"
        }),
        use_container_width=True,
        hide_index=True
    )


    # STATE / PROVINCE PERFORMANCE

    st.markdown("#### State / Province Performance")

    state_details = (
        filtered.groupby(
            ["COUNTRY", "STATE/PROVINCE"],
            dropna=False
        )
        .agg(
            Revenue=("Revenue", "sum"),
            Orders=("ORDERNUMBER", "nunique")
        )
        .reset_index()
        .sort_values("Revenue", ascending=False)
    )

    st.dataframe(
        state_details.style.format({
            "Revenue": "${:,.0f}"
        }),
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# 4. ORDER & CUSTOMER ANALYSIS
# ============================================================

with tabs[3]:

    st.subheader("Order & Customer Analysis")

    c1, c2, c3 = st.columns(3)

    with c1:

        show_kpi(
            "Revenue",
            money(total_revenue)
        )

    with c2:

        show_kpi(
            "Quantity Sold",
            f"{total_quantity:,.0f}"
        )

    with c3:

        show_kpi(
            "Total Orders",
            f"{total_orders:,}"
        )


    dated = filtered.dropna(
        subset=["ORDERDATETIME"]
    )


    # ORDER VOLUME OVER TIME

    if not dated.empty:

        order_volume = (
            dated.groupby("Year")["ORDERNUMBER"]
            .nunique()
            .reset_index(name="Total Orders")
        )

        fig = px.line(
            order_volume,
            x="Year",
            y="Total Orders",
            markers=True,
            title="Order Volume Over Time"
        )

        fig.update_traces(
            line=dict(
                color="#9c80ed",
                width=3
            ),
            fill="tozeroy",
            fillcolor="rgba(156,128,237,.18)"
        )

        st.plotly_chart(
            chart_theme(fig, 380),
            use_container_width=True
        )


    # CUSTOMER SUMMARY

    customer_summary = (
        filtered.groupby("CONTACTLASTNAME", as_index=False)
        .agg(
            Revenue=("Revenue", "sum"),
            Total_Orders=("ORDERNUMBER", "nunique"),
            Quantity_Sold=("QUANTITYORDERED", "sum"),
            Customer_Count=("Customer", "nunique")
        )
    )

    customer_summary["Average Order Value"] = (
        customer_summary["Revenue"]
        / customer_summary["Total_Orders"].replace(0, np.nan)
    )

    customer_summary = customer_summary.sort_values(
        "Revenue",
        ascending=False
    )


    cl, cr = st.columns([1, 1.15])


    # TOP 10 CUSTOMERS

    with cl:

        top_customers = (
            customer_summary
            .head(10)
            .sort_values("Revenue")
        )

        fig = px.bar(
            top_customers,
            x="Revenue",
            y="CONTACTLASTNAME",
            orientation="h",
            text="Revenue",
            title="Top 10 Customers by Revenue",
            color="Revenue",
            color_continuous_scale="Purples"
        )

        fig.update_traces(
            texttemplate="$%{x:,.0f}",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            coloraxis_showscale=False,
            yaxis_title="",
            margin=dict(l=25, r=135, t=65, b=50)
        )

        fig.update_xaxes(
            tickprefix="$",
            tickformat="~s"
        )

        st.plotly_chart(
            chart_theme(fig, 500),
            use_container_width=True
        )


    # CUSTOMER REVENUE DETAILS

    with cr:

        st.markdown("#### Customer Revenue Details")

        view = customer_summary[[
            "CONTACTLASTNAME",
            "Revenue",
            "Total_Orders",
            "Quantity_Sold",
            "Average Order Value"
        ]].rename(
            columns={
                "CONTACTLASTNAME": "Contact Last Name",
                "Total_Orders": "Total Orders",
                "Quantity_Sold": "Quantity Sold"
            }
        )

        st.dataframe(
            view.style.format({
                "Revenue": "${:,.0f}",
                "Average Order Value": "${:,.0f}",
                "Quantity Sold": "{:,.0f}"
            }),
            use_container_width=True,
            height=500,
            hide_index=True
        )


    # CUSTOMER INSIGHTS

    st.subheader("Customer Insights")

    if not customer_summary.empty:

        top_customer = customer_summary.iloc[0]

        add_insight(
            f"**Top customer surname:** "
            f"{top_customer['CONTACTLASTNAME']} generated "
            f"{money(top_customer['Revenue'])} across "
            f"{int(top_customer['Total_Orders'])} orders."
        )

        add_insight(
            f"**Average order value across filtered data:** "
            f"{money(average_order_value)}."
        )


# ============================================================
# COUNTRY MAP COORDINATES
# ============================================================

COUNTRY_COORDINATES = {

    "USA": (37.0902, -95.7129),
    "United States": (37.0902, -95.7129),
    "Canada": (56.1304, -106.3468),
    "Australia": (-25.2744, 133.7751),
    "France": (46.2276, 2.2137),
    "Spain": (40.4637, -3.7492),
    "UK": (55.3781, -3.4360),
    "United Kingdom": (55.3781, -3.4360),
    "Italy": (41.8719, 12.5674),
    "Germany": (51.1657, 10.4515),
    "Finland": (61.9241, 25.7482),
    "Norway": (60.4720, 8.4689),
    "Sweden": (60.1282, 18.6435),
    "Denmark": (56.2639, 9.5018),
    "Austria": (47.5162, 14.5501),
    "Belgium": (50.5039, 4.4699),
    "Switzerland": (46.8182, 8.2275),
    "Ireland": (53.1424, -7.6921),
    "Japan": (36.2048, 138.2529),
    "Singapore": (1.3521, 103.8198),
    "Philippines": (12.8797, 121.7740),
    "New Zealand": (-40.9006, 174.8860),
    "Netherlands": (52.1326, 5.2913),
    "Portugal": (39.3999, -8.2245),
    "Mexico": (23.6345, -102.5528),
    "Brazil": (-14.2350, -51.9253),
    "South Africa": (-30.5595, 22.9375),
    "Poland": (51.9194, 19.1451),
    "Russia": (61.5240, 105.3188),
    "China": (35.8617, 104.1954),
    "India": (20.5937, 78.9629),
    "South Korea": (35.9078, 127.7669),
    "Hong Kong": (22.3193, 114.1694),
    "Taiwan": (23.6978, 120.9605),
    "UAE": (23.4241, 53.8478),
    "Greece": (39.0742, 21.8243),
    "Argentina": (-38.4161, -63.6167),
    "Chile": (-35.6751, -71.5430),
    "Turkey": (38.9637, 35.2433),
    "Israel": (31.0461, 34.8516),
    "Saudi Arabia": (23.8859, 45.0792)

}


# ============================================================
# 5. GEOGRAPHIC SALES BASED ON COUNTRY
# ============================================================

with tabs[4]:

    st.subheader("Geographic Sales Based on Country")

    st.caption(
        "Interactive road map showing country locations, "
        "revenue contribution and product line performance."
    )


    # MAP STYLE SELECTOR

    map_style = st.selectbox(
        "Select Map Style",
        [
            "OpenStreetMap - Road Map",
            "Carto - Light Map",
            "Carto - Dark Map"
        ]
    )

    if map_style == "OpenStreetMap - Road Map":

        selected_map_style = "open-street-map"

    elif map_style == "Carto - Light Map":

        selected_map_style = "carto-positron"

    else:

        selected_map_style = "carto-darkmatter"


    # COUNTRY AND PRODUCT REVENUE

    geo = (
        filtered.groupby(
            ["COUNTRY", "PRODUCTLINE"],
            as_index=False
        )["Revenue"]
        .sum()
    )


    # TOTAL COUNTRY REVENUE

    country_totals = (
        filtered.groupby("COUNTRY", as_index=False)
        .agg(
            Revenue=("Revenue", "sum"),
            Quantity_Sold=("QUANTITYORDERED", "sum"),
            Orders=("ORDERNUMBER", "nunique")
        )
    )


    # ATTACH COUNTRY COORDINATES

    country_totals["Latitude"] = (
        country_totals["COUNTRY"]
        .map(
            lambda x: COUNTRY_COORDINATES.get(x, (None, None))[0]
        )
    )

    country_totals["Longitude"] = (
        country_totals["COUNTRY"]
        .map(
            lambda x: COUNTRY_COORDINATES.get(x, (None, None))[1]
        )
    )

    map_data = country_totals.dropna(
        subset=["Latitude", "Longitude"]
    ).copy()


    if not map_data.empty:

        # MAP SIZE REPRESENTS REVENUE

        map_data["Bubble Size"] = (
            np.sqrt(map_data["Revenue"].clip(lower=0))
        )

        fig = px.scatter_mapbox(

            map_data,

            lat="Latitude",

            lon="Longitude",

            size="Bubble Size",

            color="Revenue",

            hover_name="COUNTRY",

            hover_data={

                "Revenue": ":$,.0f",

                "Quantity_Sold": ":,.0f",

                "Orders": ":,.0f",

                "Latitude": False,

                "Longitude": False,

                "Bubble Size": False

            },

            text="COUNTRY",

            size_max=38,

            color_continuous_scale="Plasma",

            zoom=1,

            height=680,

            title="Country-wise Revenue Distribution",

            mapbox_style=selected_map_style

        )


        fig.update_traces(

            textposition="top center",

            textfont=dict(
                size=10,
                color="white"
            ),

            marker=dict(
                opacity=0.85
            )

        )


        fig.update_layout(

            mapbox=dict(
                center=dict(
                    lat=20,
                    lon=10
                ),
                zoom=1
            ),

            margin=dict(
                l=0,
                r=0,
                t=65,
                b=0
            ),

            paper_bgcolor="rgba(0,0,0,0)",

            font=dict(
                color="white"
            )

        )


        st.plotly_chart(
            fig,
            use_container_width=True
        )


        # COUNTRY MAP SUMMARY

        st.markdown("#### Country Revenue Summary")

        map_summary = country_totals.sort_values(
            "Revenue",
            ascending=False
        )

        st.dataframe(

            map_summary[
                [
                    "COUNTRY",
                    "Revenue",
                    "Quantity_Sold",
                    "Orders"
                ]
            ].style.format({

                "Revenue": "${:,.0f}",

                "Quantity_Sold": "{:,.0f}",

                "Orders": "{:,.0f}"

            }),

            use_container_width=True,

            hide_index=True

        )


    else:

        st.warning(
            "No country coordinates are available for the selected data. "
            "Check the country names in your dataset."
        )


    # COUNTRY × PRODUCT LINE REVENUE

    st.markdown("#### Country × Product Line Revenue")

    geo_pivot = pd.pivot_table(

        filtered,

        index="COUNTRY",

        columns="PRODUCTLINE",

        values="Revenue",

        aggfunc="sum",

        fill_value=0,

        margins=True,

        margins_name="Total"

    )

    st.dataframe(

        geo_pivot.style.format("${:,.0f}"),

        use_container_width=True

    )


    # GEOGRAPHIC INSIGHTS

    top_geo = (
        filtered.groupby("COUNTRY")["Revenue"]
        .sum()
        .sort_values(ascending=False)
    )

    if not top_geo.empty:

        add_insight(

            f"**Leading market:** {top_geo.index[0]} "
            f"has the highest revenue at "
            f"{money(top_geo.iloc[0])}."

        )


# ============================================================
# FOOTER AND DATA QUALITY
# ============================================================

st.divider()

with st.expander("📁 Data Details and Quality Checks"):

    st.write(
        "Rows after cleaning:",
        f"{len(filtered):,}"
    )

    st.write(
        "Unique order numbers:",
        f"{filtered['ORDERNUMBER'].nunique():,}"
    )

    st.write(
        "Unique customers:",
        f"{filtered['Customer'].nunique():,}"
    )

    st.write(
        "Date range:",
        str(filtered["ORDERDATETIME"].min()),
        "to",
        str(filtered["ORDERDATETIME"].max())
    )

    st.write(
        "Source columns:",
        list(raw.columns)
    )

    st.caption(
        "Revenue is calculated as QUANTITYORDERED × PRICEEACH."
    )

    st.download_button(

        "⬇ Download Filtered Data as CSV",

        data=filtered.to_csv(
            index=False
        ).encode("utf-8"),

        file_name="vehicle_orders_filtered.csv",

        mime="text/csv"

    )

st.caption(
    "Vehicle Orders Sales Analytics Dashboard | Built with Python and Streamlit"
)
