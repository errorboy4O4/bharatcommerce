"""
BharatCommerce — E-Commerce Business Intelligence Dashboard
============================================================
A 5-tab interactive BI dashboard on 96,478 delivered orders from
the Olist Brazilian E-Commerce dataset. Numbers in chart titles and
notes are calculated from the data, not typed in.

Run: streamlit run src/app.py
"""

import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats
import os

# ── Page Config ──────────────────────────────────────────────
st.set_page_config(
    page_title="BharatCommerce — BI Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Custom CSS ───────────────────────────────────────────────
st.markdown("""
<style>
    /* Clean up padding */
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 1rem;
    }
    /* Style metric cards */
    [data-testid="stMetric"] {
        background: linear-gradient(135deg, #667eea11, #764ba211);
        border: 1px solid #e0e0e0;
        border-radius: 10px;
        padding: 15px 20px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.04);
    }
    [data-testid="stMetric"] label {
        font-size: 0.85rem !important;
    }
    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 10px 20px;
        font-weight: 600;
    }
    /* Header */
    .dashboard-header {
        background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
        color: white;
        padding: 1.8rem 2rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
    }
    .dashboard-header h1 {
        margin: 0;
        font-size: 1.9rem;
        font-weight: 700;
    }
    .dashboard-header p {
        margin: 0.3rem 0 0 0;
        opacity: 0.8;
        font-size: 0.95rem;
    }
</style>
""", unsafe_allow_html=True)


# ── Database Connection ──────────────────────────────────────
def _build_db_from_csvs(csv_dir, db_path):
    """Build SQLite database from CSV files in given directory."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    tables = {
        "customers": "olist_customers_dataset.csv",
        "orders": "olist_orders_dataset.csv",
        "order_items": "olist_order_items_dataset.csv",
        "order_payments": "olist_order_payments_dataset.csv",
        "order_reviews": "olist_order_reviews_dataset.csv",
        "sellers": "olist_sellers_dataset.csv",
        "geolocation": "olist_geolocation_dataset.csv",
    }
    for table_name, csv_file in tables.items():
        df = pd.read_csv(os.path.join(csv_dir, csv_file))
        df.to_sql(table_name, conn, if_exists="replace", index=False)
    # Products with translation merge
    products = pd.read_csv(os.path.join(csv_dir, "olist_products_dataset.csv"))
    translation = pd.read_csv(os.path.join(csv_dir, "product_category_name_translation.csv"))
    products = products.merge(translation, on="product_category_name", how="left")
    products.to_sql("products", conn, if_exists="replace", index=False)
    conn.commit()
    conn.close()


def _download_from_kaggle(dest_dir):
    """Download Olist dataset directly from Kaggle API."""
    import urllib.request
    import zipfile

    os.makedirs(dest_dir, exist_ok=True)

    # Get token — supports both new KGAT_ format and old username/key format
    kaggle_token = ""
    username = ""
    key = ""

    if hasattr(st, "secrets"):
        kaggle_token = st.secrets.get("KAGGLE_API_TOKEN", "")
        username = st.secrets.get("KAGGLE_USERNAME", "")
        key = st.secrets.get("KAGGLE_KEY", "")

    if not kaggle_token:
        kaggle_token = os.environ.get("KAGGLE_API_TOKEN", "")
    if not username:
        username = os.environ.get("KAGGLE_USERNAME", "")
    if not key:
        key = os.environ.get("KAGGLE_KEY", "")

    url = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"
    req = urllib.request.Request(url)

    if kaggle_token:
        # New KGAT_ token format — use Bearer auth
        req.add_header("Authorization", f"Bearer {kaggle_token}")
    elif username and key:
        # Old username/key format — use Basic auth
        import base64
        credentials = base64.b64encode(f"{username}:{key}".encode()).decode()
        req.add_header("Authorization", f"Basic {credentials}")
    else:
        return False

    zip_path = os.path.join(dest_dir, "dataset.zip")

    with urllib.request.urlopen(req) as response:
        with open(zip_path, "wb") as f:
            f.write(response.read())

    # Extract
    with zipfile.ZipFile(zip_path, "r") as z:
        z.extractall(dest_dir)

    os.remove(zip_path)
    return True


@st.cache_resource
def get_connection():
    """Get SQLite connection. Auto-downloads dataset if needed."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    possible_paths = [
        os.path.join(base_dir, "data", "bharatcommerce.db"),
        os.path.join("data", "bharatcommerce.db"),
        "bharatcommerce.db",
    ]
    for path in possible_paths:
        if os.path.exists(path):
            return sqlite3.connect(path, check_same_thread=False)

    # Database not found — try to build it
    raw_dir = os.path.join(base_dir, "data", "raw")
    db_path = possible_paths[0]

    # Check if raw CSVs exist locally
    if os.path.exists(raw_dir) and os.path.exists(os.path.join(raw_dir, "olist_orders_dataset.csv")):
        with st.spinner("Building database from local CSVs..."):
            _build_db_from_csvs(raw_dir, db_path)
            return sqlite3.connect(db_path, check_same_thread=False)

    # Try downloading from Kaggle API
    try:
        with st.spinner("Downloading dataset from Kaggle (first run only — takes ~30s)..."):
            os.makedirs(raw_dir, exist_ok=True)
            if _download_from_kaggle(raw_dir):
                _build_db_from_csvs(raw_dir, db_path)
                return sqlite3.connect(db_path, check_same_thread=False)
            else:
                st.error("Kaggle credentials not found. Add KAGGLE_API_TOKEN to Streamlit Secrets.")
                st.stop()
    except Exception as e:
        st.error(f"Could not download dataset: {e}")
        st.info("Run `python src/setup_db.py` locally first, or check Kaggle credentials in Secrets.")
        st.stop()


@st.cache_data(ttl=600)
def run_query(query):
    """Run a SQL query and return a DataFrame."""
    conn = get_connection()
    return pd.read_sql_query(query, conn)


def load_sql(filename):
    """Read one of the queries in sql/queries/, so the app and the repo share it."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(base_dir, "sql", "queries", filename), encoding="utf-8") as f:
        return f.read()


# An order can have more than one review. Joining this instead of the raw table
# keeps one row per order, so revenue and orders are not counted twice.
REVIEWS = """(SELECT order_id, AVG(review_score) AS review_score
              FROM order_reviews GROUP BY order_id)"""

STATE_NAMES = {
    "AL": "Alagoas", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará",
    "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás",
    "MA": "Maranhão", "MG": "Minas Gerais",
    "PA": "Pará", "PR": "Paraná", "RJ": "Rio de Janeiro",
    "RS": "Rio Grande do Sul", "SC": "Santa Catarina", "SP": "São Paulo",
}


# ── Plotly Template ──────────────────────────────────────────
PLOTLY_TEMPLATE = "plotly_white"
COLORS = {
    "primary": "#4361ee",
    "secondary": "#3a0ca3",
    "success": "#06d6a0",
    "warning": "#ffd166",
    "danger": "#ef476f",
    "info": "#118ab2",
    "palette": ["#4361ee", "#3a0ca3", "#7209b7", "#f72585",
                "#4cc9f0", "#06d6a0", "#ffd166", "#ef476f"],
}


def styled_header(title, subtitle=""):
    """Render the dashboard header."""
    st.markdown(f"""
    <div class="dashboard-header">
        <h1>📊 {title}</h1>
        <p>{subtitle}</p>
    </div>
    """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════
#                        HEADER
# ══════════════════════════════════════════════════════════════

styled_header(
    "BharatCommerce — Business Intelligence Dashboard",
    "96,478 delivered orders, September 2016 to August 2018 | Olist Brazilian E-Commerce Dataset"
)

# ══════════════════════════════════════════════════════════════
#                        TABS
# ══════════════════════════════════════════════════════════════

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📈 Executive Summary",
    "👥 Customer Intelligence",
    "🚚 Operations",
    "🏪 Seller Scorecard",
    "🔍 Deep Dive",
])


# ══════════════════════════════════════════════════════════════
#              TAB 1: EXECUTIVE SUMMARY
# ══════════════════════════════════════════════════════════════

with tab1:

    # ── KPI Row ──────────────────────────────────────────────
    kpi_data = run_query(f"""
        SELECT
            ROUND(SUM(oi.price + oi.freight_value), 2) AS total_revenue,
            COUNT(DISTINCT o.order_id) AS total_orders,
            ROUND(AVG(oi.price + oi.freight_value), 2) AS avg_order_item_value,
            (SELECT ROUND(AVG(r.review_score), 2)
             FROM {REVIEWS} r JOIN orders d ON d.order_id = r.order_id
             WHERE d.order_status = 'delivered') AS avg_review,
            COUNT(DISTINCT c.customer_unique_id) AS unique_customers,
            COUNT(DISTINCT oi.seller_id) AS active_sellers
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status = 'delivered'
    """)

    k = kpi_data.iloc[0]
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Total Revenue", f"R$ {k['total_revenue'] / 1e6:.2f}M")
    c2.metric("Total Orders", f"{int(k['total_orders']):,}")
    c3.metric("Avg Order Item Value", f"R$ {k['avg_order_item_value']:,.0f}")
    c4.metric("Avg Review Score", f"⭐ {k['avg_review']:.2f}")
    c5.metric("Unique Customers", f"{int(k['unique_customers']):,}")
    c6.metric("Active Sellers", f"{int(k['active_sellers']):,}")

    st.divider()

    # ── Revenue Trend ────────────────────────────────────────
    revenue_df = run_query("""
        SELECT
            strftime('%Y-%m', o.order_purchase_timestamp) AS month,
            ROUND(SUM(oi.price + oi.freight_value), 2) AS revenue,
            COUNT(DISTINCT o.order_id) AS orders
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_status = 'delivered'
        GROUP BY month
        HAVING month >= '2017-01'
        ORDER BY month
    """)

    month_rev = revenue_df.set_index("month")["revenue"]
    rev_growth = month_rev["2018-01"] / month_rev["2017-01"]
    rev_2018 = month_rev["2018-01":"2018-08"]

    fig_rev = make_subplots(specs=[[{"secondary_y": True}]])
    fig_rev.add_trace(
        go.Bar(
            x=revenue_df["month"], y=revenue_df["revenue"],
            name="Revenue (R$)", marker_color=COLORS["primary"],
            opacity=0.7,
        ),
        secondary_y=False,
    )
    fig_rev.add_trace(
        go.Scatter(
            x=revenue_df["month"], y=revenue_df["orders"],
            name="Orders", mode="lines+markers",
            line=dict(color=COLORS["danger"], width=2.5),
            marker=dict(size=5),
        ),
        secondary_y=True,
    )
    fig_rev.update_layout(
        title=f"Monthly revenue grew {rev_growth:.1f}x from January 2017 to January 2018",
        template=PLOTLY_TEMPLATE,
        height=420,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        margin=dict(t=85, b=40),
    )
    fig_rev.update_yaxes(title_text="Revenue (R$)", secondary_y=False)
    fig_rev.update_yaxes(title_text="Order Count", secondary_y=True)
    st.plotly_chart(fig_rev, use_container_width=True)

    # ── Revenue by State + Top Categories ────────────────────
    col_left, col_right = st.columns(2)

    with col_left:
        state_rev = run_query("""
            SELECT
                c.customer_state AS state,
                ROUND(SUM(oi.price + oi.freight_value), 2) AS revenue,
                SUM(oi.price + oi.freight_value) * 100.0
                    / SUM(SUM(oi.price + oi.freight_value)) OVER () AS pct
            FROM orders o
            JOIN order_items oi ON o.order_id = oi.order_id
            JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.order_status = 'delivered'
            GROUP BY state
            ORDER BY revenue DESC
            LIMIT 10
        """)
        fig_state = px.bar(
            state_rev, x="state", y="revenue", color="revenue",
            color_continuous_scale="Blues",
            title=f"{', '.join(state_rev['state'][:3])} bring in {state_rev['pct'][:3].sum():.1f}% of revenue",
        )
        fig_state.update_layout(
            template=PLOTLY_TEMPLATE, height=380,
            showlegend=False, coloraxis_showscale=False,
            margin=dict(t=50, b=40),
        )
        fig_state.update_xaxes(title="")
        fig_state.update_yaxes(title="Revenue (R$)")
        st.plotly_chart(fig_state, use_container_width=True)

    with col_right:
        cat_rev = run_query("""
            SELECT
                COALESCE(p.product_category_name_english, 'uncategorized') AS category,
                ROUND(SUM(oi.price), 2) AS revenue,
                SUM(oi.price) * 100.0 / SUM(SUM(oi.price)) OVER () AS pct
            FROM order_items oi
            JOIN products p ON oi.product_id = p.product_id
            JOIN orders o ON oi.order_id = o.order_id
            WHERE o.order_status = 'delivered'
            GROUP BY category
            ORDER BY revenue DESC
            LIMIT 10
        """)
        fig_cat = px.bar(
            cat_rev, x="revenue", y="category", orientation="h",
            color="revenue", color_continuous_scale="Purples",
            title=f"Top 10 categories make up {cat_rev['pct'].sum():.1f}% of product sales",
        )
        fig_cat.update_layout(
            template=PLOTLY_TEMPLATE, height=380,
            showlegend=False, coloraxis_showscale=False,
            margin=dict(t=50, b=40),
            yaxis=dict(autorange="reversed"),
        )
        fig_cat.update_xaxes(title="Product sales, without freight (R$)")
        fig_cat.update_yaxes(title="")
        st.plotly_chart(fig_cat, use_container_width=True)

    st.info(f"""
    **What this shows:** monthly revenue grew {rev_growth:.1f}x between January 2017 and January
    2018. From January to August 2018 it stayed between R\\$ {rev_2018.min() / 1e6:.2f}M and
    R\\$ {rev_2018.max() / 1e6:.2f}M a month.
    """)


# ══════════════════════════════════════════════════════════════
#           TAB 2: CUSTOMER INTELLIGENCE
# ══════════════════════════════════════════════════════════════

with tab2:

    # ── Customers ────────────────────────────────────────────
    # Group rules live in the SQL file. Frequency is the real order count,
    # because 97% of customers ordered once.
    rfm_df = run_query(load_sql("02_rfm_segmentation.sql"))

    # A few people appear in two states. Each is counted where they first ordered.
    cust_state = run_query("""
        WITH first_order AS (
            SELECT c.customer_unique_id, c.customer_state,
                ROW_NUMBER() OVER (
                    PARTITION BY c.customer_unique_id
                    ORDER BY o.order_purchase_timestamp, o.order_id) AS n
            FROM customers c
            JOIN orders o ON c.customer_id = o.customer_id
            WHERE o.order_status = 'delivered'
        )
        SELECT customer_state AS state, COUNT(*) AS customers,
            COUNT(*) * 100.0 / SUM(COUNT(*)) OVER () AS pct
        FROM first_order
        WHERE n = 1
        GROUP BY customer_state
        ORDER BY customers DESC
    """)

    # KPI row
    total_cust = len(rfm_df)
    repeat = rfm_df["frequency"] > 1
    repeat_cust = int(repeat.sum())
    repeat_pct = repeat_cust / total_cust * 100
    repeat_rev_pct = rfm_df.loc[repeat, "monetary"].sum() / rfm_df["monetary"].sum() * 100

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Customers", f"{total_cust:,}")
    c2.metric("Ordered More Than Once", f"{repeat_cust:,}")
    c3.metric("Share of Customers", f"{repeat_pct:.1f}%")
    c4.metric("Their Share of Revenue", f"{repeat_rev_pct:.1f}%")

    st.divider()

    col_left, col_right = st.columns(2)

    with col_left:
        top_states = cust_state.head(10).copy()
        top_states["name"] = top_states["state"].map(STATE_NAMES).fillna(top_states["state"])
        fig_states = px.bar(
            top_states, x="customers", y="name", orientation="h",
            text=top_states["pct"].map("{:.1f}%".format),
            color_discrete_sequence=[COLORS["primary"]],
            title=f"Three states have {cust_state['pct'][:3].sum():.1f}% of customers",
        )
        fig_states.update_layout(
            template=PLOTLY_TEMPLATE, height=440,
            margin=dict(t=50, b=40),
            yaxis=dict(autorange="reversed", title=""),
            xaxis=dict(title="Customers", range=[0, top_states["customers"].max() * 1.15]),
        )
        fig_states.update_traces(textposition="outside")
        st.plotly_chart(fig_states, use_container_width=True)

    with col_right:
        groups = rfm_df.groupby("segment").agg(
            customers=("monetary", "size"), revenue=("monetary", "sum"),
        )
        groups = (groups / groups.sum() * 100).reindex([
            "One order, last 180 days, high spend", "One order, last 180 days",
            "One order, older, high spend", "One order, older",
            "Repeat, last 180 days", "Repeat, older",
        ])
        fig_groups = go.Figure([
            go.Bar(
                y=groups.index, x=groups[col], name=name, orientation="h",
                marker_color=color, text=groups[col].map("{:.1f}%".format),
                textposition="outside",
            )
            for col, name, color in [
                ("customers", "% of customers", COLORS["primary"]),
                ("revenue", "% of revenue", COLORS["success"]),
            ]
        ])
        fig_groups.update_layout(
            template=PLOTLY_TEMPLATE, height=440, barmode="group",
            title="Customers by how recently, how often and how much they buy",
            margin=dict(t=80, b=40),
            legend=dict(orientation="h", yanchor="bottom", y=1.0, traceorder="normal"),
            yaxis=dict(autorange="reversed", title="", automargin=True),
            xaxis=dict(title="%", range=[0, groups.max().max() * 1.15]),
        )
        st.plotly_chart(fig_groups, use_container_width=True)
        st.caption(
            "Counted back from the last delivered order in the data (29 August 2018). "
            "High spend means the top fifth of customers by total spent."
        )

    # ── Cohort Retention Heatmap ─────────────────────────────
    st.subheader("Cohort Retention Heatmap")

    cohort_df = run_query("""
        WITH customer_orders AS (
            SELECT c.customer_unique_id, o.order_id,
                o.order_purchase_timestamp,
                strftime('%Y-%m', MIN(o.order_purchase_timestamp) OVER (
                    PARTITION BY c.customer_unique_id)) AS cohort_month,
                strftime('%Y-%m', o.order_purchase_timestamp) AS order_month
            FROM customers c
            JOIN orders o ON c.customer_id = o.customer_id
            WHERE o.order_status = 'delivered'
        ),
        cohort_activity AS (
            SELECT customer_unique_id, cohort_month, order_month,
                (CAST(strftime('%Y', order_month || '-01') AS INT) * 12
                 + CAST(strftime('%m', order_month || '-01') AS INT))
                - (CAST(strftime('%Y', cohort_month || '-01') AS INT) * 12
                 + CAST(strftime('%m', cohort_month || '-01') AS INT))
                AS months_since_first
            FROM customer_orders
        ),
        cohort_sizes AS (
            SELECT cohort_month, COUNT(DISTINCT customer_unique_id) AS cohort_size
            FROM cohort_activity WHERE months_since_first = 0
            GROUP BY cohort_month
        ),
        cohort_retention AS (
            SELECT ca.cohort_month, ca.months_since_first,
                COUNT(DISTINCT ca.customer_unique_id) AS active_customers
            FROM cohort_activity ca
            WHERE ca.months_since_first >= 0
              AND ca.cohort_month >= '2017-01' AND ca.cohort_month <= '2018-02'
            GROUP BY ca.cohort_month, ca.months_since_first
        )
        SELECT cr.cohort_month, cs.cohort_size, cr.months_since_first,
            ROUND(cr.active_customers * 100.0 / cs.cohort_size, 2) AS retention_pct
        FROM cohort_retention cr
        JOIN cohort_sizes cs ON cr.cohort_month = cs.cohort_month
        WHERE cr.months_since_first <= 6
        ORDER BY cr.cohort_month, cr.months_since_first
    """)

    pivot = cohort_df.pivot_table(
        index="cohort_month", columns="months_since_first",
        values="retention_pct", aggfunc="first",
    ).fillna(0)

    # Month 0 is 100% by definition and would wash out every other cell.
    pivot = pivot.drop(columns=0)

    fig_heatmap = px.imshow(
        pivot.values,
        labels=dict(x="Months After First Purchase", y="Cohort", color="Retention %"),
        x=[f"Month {int(c)}" for c in pivot.columns],
        y=pivot.index.tolist(),
        color_continuous_scale="Blues",
        text_auto=".2f",
        aspect="auto",
        title="Share of each month's new customers who ordered again, by months since first order",
    )
    fig_heatmap.update_layout(
        template=PLOTLY_TEMPLATE, height=420,
        margin=dict(t=50, b=40),
    )
    st.plotly_chart(fig_heatmap, use_container_width=True)

    second_order = run_query("""
        WITH seq AS (
            SELECT c.customer_unique_id, o.order_purchase_timestamp AS ts,
                ROW_NUMBER() OVER (
                    PARTITION BY c.customer_unique_id
                    ORDER BY o.order_purchase_timestamp, o.order_id) AS n
            FROM customers c
            JOIN orders o ON c.customer_id = o.customer_id
            WHERE o.order_status = 'delivered'
        )
        SELECT SUM(date(a.ts) = date(b.ts)) AS same_day, COUNT(*) AS total
        FROM seq a
        JOIN seq b ON a.customer_unique_id = b.customer_unique_id AND a.n = 1 AND b.n = 2
    """).iloc[0]

    st.info(f"""
    **What this shows:** {repeat_cust:,} of {total_cust:,} customers ({repeat_pct:.1f}%) ordered more
    than once, and {int(second_order['same_day']):,} of them placed the second order on the same day as
    the first. In every monthly group shown, at most {pivot.max().max():.2f}% ordered again in any
    one of the next six months.
    """)


# ══════════════════════════════════════════════════════════════
#              TAB 3: OPERATIONS
# ══════════════════════════════════════════════════════════════

with tab3:

    # ── KPIs ─────────────────────────────────────────────────
    # Late means the parcel arrived after the promised date. Arriving on that
    # date is on time: the data stores the promise as midnight at its start.
    ops_kpi = run_query(f"""
        SELECT
            ROUND(AVG(CAST(julianday(o.order_delivered_customer_date)
                - julianday(o.order_purchase_timestamp) AS REAL)), 1) AS avg_delivery_days,
            ROUND(SUM(CASE WHEN date(o.order_delivered_customer_date)
                > date(o.order_estimated_delivery_date) THEN 1 ELSE 0 END)
                * 100.0 / COUNT(*), 1) AS late_pct,
            ROUND(AVG(CASE WHEN date(o.order_delivered_customer_date)
                > date(o.order_estimated_delivery_date)
                THEN r.review_score END), 2) AS late_avg_review,
            ROUND(AVG(CASE WHEN date(o.order_delivered_customer_date)
                <= date(o.order_estimated_delivery_date)
                THEN r.review_score END), 2) AS ontime_avg_review
        FROM orders o
        LEFT JOIN {REVIEWS} r ON o.order_id = r.order_id
        WHERE o.order_status = 'delivered'
          AND o.order_delivered_customer_date IS NOT NULL
          AND o.order_estimated_delivery_date IS NOT NULL
    """)

    ok = ops_kpi.iloc[0]
    review_gap = ok["ontime_avg_review"] - ok["late_avg_review"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Avg Delivery Time", f"{ok['avg_delivery_days']} days")
    c2.metric("Late Delivery Rate", f"{ok['late_pct']}%")
    c3.metric("On-Time Avg Review", f"⭐ {ok['ontime_avg_review']}")
    c4.metric("Late Avg Review", f"⭐ {ok['late_avg_review']}", f"-{review_gap:.2f} stars")

    st.divider()

    col_left, col_right = st.columns(2)

    with col_left:
        # Delivery by state
        state_del = run_query("""
            SELECT c.customer_state AS state,
                ROUND(AVG(CAST(julianday(o.order_delivered_customer_date)
                    - julianday(o.order_purchase_timestamp) AS REAL)), 1) AS avg_days,
                ROUND(SUM(CASE WHEN date(o.order_delivered_customer_date)
                    > date(o.order_estimated_delivery_date) THEN 1 ELSE 0 END)
                    * 100.0 / COUNT(*), 1) AS late_pct
            FROM orders o
            JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.order_status = 'delivered'
              AND o.order_delivered_customer_date IS NOT NULL
              AND o.order_estimated_delivery_date IS NOT NULL
            GROUP BY state
            HAVING COUNT(*) >= 100
            ORDER BY avg_days DESC
        """)

        slowest, fastest = state_del.iloc[0], state_del.iloc[-1]
        fig_del = px.bar(
            state_del, x="state", y="avg_days", color="late_pct",
            color_continuous_scale="RdYlGn_r",
            title=(f"Delivery takes {fastest['avg_days']:.0f} days in {STATE_NAMES.get(fastest['state'], fastest['state'])}, "
                   f"{slowest['avg_days']:.0f} in {STATE_NAMES.get(slowest['state'], slowest['state'])}"),
        )
        fig_del.update_layout(
            template=PLOTLY_TEMPLATE, height=400,
            coloraxis_colorbar_title="Late %",
            margin=dict(t=50, b=40),
        )
        fig_del.update_xaxes(title="Customer state (100 or more orders)")
        fig_del.update_yaxes(title="Avg Delivery Days")
        st.plotly_chart(fig_del, use_container_width=True)

    with col_right:
        # Delivery vs Reviews scatter
        bucket_df = run_query("""
            SELECT
                CASE
                    WHEN days_late <= -15 THEN -20
                    WHEN days_late <= -8 THEN -11
                    WHEN days_late <= -3 THEN -5
                    WHEN days_late <= -1 THEN -1
                    WHEN days_late = 0 THEN 0
                    WHEN days_late <= 2 THEN 1
                    WHEN days_late <= 5 THEN 4
                    WHEN days_late <= 10 THEN 8
                    WHEN days_late <= 20 THEN 15
                    WHEN days_late <= 40 THEN 30
                    ELSE 50
                END AS bucket_center,
                CASE
                    WHEN days_late <= -15 THEN '15+ early'
                    WHEN days_late <= -8 THEN '8-14 early'
                    WHEN days_late <= -3 THEN '3-7 early'
                    WHEN days_late <= -1 THEN '1-2 early'
                    WHEN days_late = 0 THEN 'On time'
                    WHEN days_late <= 2 THEN '1-2 late'
                    WHEN days_late <= 5 THEN '3-5 late'
                    WHEN days_late <= 10 THEN '6-10 late'
                    WHEN days_late <= 20 THEN '11-20 late'
                    WHEN days_late <= 40 THEN '21-40 late'
                    ELSE '40+ late'
                END AS label,
                ROUND(AVG(review_score), 2) AS avg_review,
                COUNT(*) AS orders
            FROM (
                SELECT
                    CAST(julianday(date(o.order_delivered_customer_date))
                         - julianday(date(o.order_estimated_delivery_date)) AS INTEGER) AS days_late,
                    r.review_score
                FROM orders o
                JOIN order_reviews r ON o.order_id = r.order_id
                WHERE o.order_status = 'delivered'
                  AND o.order_delivered_customer_date IS NOT NULL
                  AND o.order_estimated_delivery_date IS NOT NULL
            )
            GROUP BY bucket_center, label
            HAVING orders >= 20
            ORDER BY bucket_center
        """)

        # Add trend line
        raw_delivery = run_query("""
            SELECT
                CAST(julianday(date(o.order_delivered_customer_date))
                     - julianday(date(o.order_estimated_delivery_date)) AS INTEGER) AS days_late,
                r.review_score
            FROM orders o
            JOIN order_reviews r ON o.order_id = r.order_id
            WHERE o.order_status = 'delivered'
              AND o.order_delivered_customer_date IS NOT NULL
              AND o.order_estimated_delivery_date IS NOT NULL
        """)
        slope, intercept, r_val, p_val, std_err = stats.linregress(
            raw_delivery["days_late"], raw_delivery["review_score"]
        )
        very_late = raw_delivery.loc[raw_delivery["days_late"] >= 6, "review_score"]

        fig_corr = px.scatter(
            bucket_df, x="bucket_center", y="avg_review",
            size="orders", text="label",
            title=f"Late orders average {ok['late_avg_review']} stars, on-time orders {ok['ontime_avg_review']}",
        )

        x_line = [-25, 50]
        y_line = [intercept + slope * x for x in x_line]
        fig_corr.add_trace(go.Scatter(
            x=x_line, y=y_line, mode="lines",
            line=dict(color="red", dash="dash", width=2),
            name=f"Trend (r={r_val:.2f})",
        ))

        fig_corr.update_layout(
            template=PLOTLY_TEMPLATE, height=400,
            xaxis_title="Days vs Estimated Delivery (negative = early)",
            yaxis_title="Average Review Score",
            margin=dict(t=50, b=40),
        )
        fig_corr.update_traces(textposition="top center", selector=dict(mode="markers+text"))
        st.plotly_chart(fig_corr, use_container_width=True)

    st.info(f"""
    **What this shows:** orders that arrived after the promised date average
    {ok['late_avg_review']} stars, against {ok['ontime_avg_review']} for the rest, a gap of
    {review_gap:.2f}. Of orders six or more days late, {(very_late <= 2).mean() * 100:.0f}% got one or
    two stars. Later delivery goes with lower scores (r = {r_val:.2f}), but this data cannot prove
    that lateness alone is the cause.
    """)


# ══════════════════════════════════════════════════════════════
#              TAB 4: SELLER SCORECARD
# ══════════════════════════════════════════════════════════════

with tab4:

    # ── Concentration KPIs ───────────────────────────────────
    conc_data = run_query("""
        WITH seller_rev AS (
            SELECT oi.seller_id, SUM(oi.price + oi.freight_value) AS revenue
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.order_id
            WHERE o.order_status = 'delivered'
            GROUP BY oi.seller_id
        ),
        ranked AS (
            SELECT seller_id, revenue,
                ROW_NUMBER() OVER (ORDER BY revenue DESC) AS rn,
                COUNT(*) OVER () AS total,
                SUM(revenue) OVER () AS grand_total,
                SUM(revenue) OVER (ORDER BY revenue DESC
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_rev
            FROM seller_rev
        )
        SELECT
            MAX(CASE WHEN rn * 1.0 / total <= 0.01 THEN ROUND(cum_rev * 100.0 / grand_total, 1) END) AS top_1_pct,
            MAX(CASE WHEN rn * 1.0 / total <= 0.10 THEN ROUND(cum_rev * 100.0 / grand_total, 1) END) AS top_10_pct,
            MAX(CASE WHEN rn * 1.0 / total <= 0.20 THEN ROUND(cum_rev * 100.0 / grand_total, 1) END) AS top_20_pct,
            total AS total_sellers
        FROM ranked
    """)

    cd = conc_data.iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Active Sellers", f"{int(cd['total_sellers']):,}")
    c2.metric("Top 1% Sellers → Revenue", f"{cd['top_1_pct']}%")
    c3.metric("Top 10% Sellers → Revenue", f"{cd['top_10_pct']}%")
    c4.metric("Top 20% Sellers → Revenue", f"{cd['top_20_pct']}%")

    st.divider()

    col_left, col_right = st.columns(2)

    with col_left:
        # Seller decile chart
        decile_df = run_query("""
            WITH seller_rev AS (
                SELECT oi.seller_id, ROUND(SUM(oi.price + oi.freight_value), 2) AS revenue
                FROM order_items oi
                JOIN orders o ON oi.order_id = o.order_id
                WHERE o.order_status = 'delivered'
                GROUP BY oi.seller_id
            ),
            deciles AS (
                SELECT *, NTILE(10) OVER (ORDER BY revenue DESC) AS decile
                FROM seller_rev
            )
            SELECT decile,
                COUNT(*) AS sellers,
                ROUND(SUM(revenue), 0) AS revenue,
                ROUND(SUM(revenue) * 100.0 / (SELECT SUM(revenue) FROM seller_rev), 1) AS pct
            FROM deciles
            GROUP BY decile
            ORDER BY decile
        """)

        fig_decile = px.bar(
            decile_df, x="decile", y="pct",
            text="pct",
            color="pct", color_continuous_scale="Reds",
            title="Share of revenue by seller group, from the largest tenth to the smallest",
        )
        fig_decile.update_layout(
            template=PLOTLY_TEMPLATE, height=400,
            showlegend=False, coloraxis_showscale=False,
            margin=dict(t=50, b=40),
            xaxis=dict(dtick=1),
        )
        fig_decile.update_xaxes(title="Seller Decile (1 = Top 10%)")
        fig_decile.update_yaxes(title="% of Total Revenue")
        fig_decile.update_traces(textposition="outside", texttemplate="%{text}%")
        st.plotly_chart(fig_decile, use_container_width=True)

    with col_right:
        # Bottom sellers table
        bottom_sellers = run_query("""
            WITH sd AS (
                SELECT oi.seller_id, s.seller_state,
                    COUNT(DISTINCT o.order_id) AS orders,
                    ROUND(SUM(oi.price + oi.freight_value), 2) AS revenue,
                    ROUND(AVG(CAST(julianday(o.order_delivered_carrier_date)
                        - julianday(o.order_purchase_timestamp) AS REAL)), 1) AS ship_days,
                    ROUND(COUNT(DISTINCT CASE WHEN date(o.order_delivered_customer_date)
                        > date(o.order_estimated_delivery_date) THEN o.order_id END)
                        * 100.0 / COUNT(DISTINCT o.order_id), 1) AS late_pct
                FROM order_items oi
                JOIN orders o ON oi.order_id = o.order_id
                JOIN sellers s ON oi.seller_id = s.seller_id
                WHERE o.order_status = 'delivered'
                  AND o.order_delivered_customer_date IS NOT NULL
                  AND o.order_delivered_carrier_date IS NOT NULL
                GROUP BY oi.seller_id, s.seller_state
                HAVING orders >= 10
            ),
            sr AS (
                SELECT oi.seller_id,
                    ROUND(AVG(r.review_score), 2) AS avg_review,
                    ROUND(SUM(CASE WHEN r.review_score <= 2 THEN 1 ELSE 0 END)
                        * 100.0 / COUNT(*), 1) AS bad_pct
                FROM (SELECT DISTINCT seller_id, order_id FROM order_items) oi
                JOIN orders o ON oi.order_id = o.order_id
                JOIN order_reviews r ON o.order_id = r.order_id
                WHERE o.order_status = 'delivered'
                GROUP BY oi.seller_id
            )
            SELECT sd.seller_id, sd.seller_state AS state, sd.orders, sd.revenue,
                sd.ship_days, sd.late_pct, sr.avg_review, sr.bad_pct
            FROM sd
            JOIN sr ON sd.seller_id = sr.seller_id
            ORDER BY sr.avg_review ASC
            LIMIT 10
        """)

        st.markdown("##### Ten lowest-rated sellers with 10 or more delivered orders")
        st.dataframe(
            bottom_sellers.style.format({
                "revenue": "R$ {:,.0f}",
                "ship_days": "{:.1f}",
                "late_pct": "{:.1f}%",
                "avg_review": "{:.2f}",
                "bad_pct": "{:.1f}%",
            }).background_gradient(subset=["avg_review"], cmap="RdYlGn")
            .background_gradient(subset=["late_pct"], cmap="RdYlGn_r"),
            use_container_width=True,
            height=400,
        )

    st.info("""
    **How to read this:** revenue is what buyers paid for each seller's items plus freight, on
    delivered orders. Several of the lowest-rated sellers have only 10 to 20 orders, so a few bad
    reviews move their average a lot.
    """)


# ══════════════════════════════════════════════════════════════
#              TAB 5: DEEP DIVE
# ══════════════════════════════════════════════════════════════

with tab5:

    # ── Filters ──────────────────────────────────────────────
    st.markdown("##### 🔍 Filter & Explore the Data")

    fc1, fc2, fc3 = st.columns(3)

    # Get filter options
    states = run_query("SELECT DISTINCT customer_state FROM customers ORDER BY customer_state")
    categories = run_query("""
        SELECT DISTINCT COALESCE(product_category_name_english, 'uncategorized') AS cat
        FROM products ORDER BY cat
    """)

    with fc1:
        selected_states = st.multiselect(
            "Select States", states["customer_state"].tolist(),
            default=["SP", "RJ", "MG"],
        )
    with fc2:
        selected_cats = st.multiselect(
            "Select Categories", categories["cat"].tolist(),
            default=["health_beauty", "watches_gifts", "bed_bath_table", "sports_leisure", "computers_accessories"],
        )
    with fc3:
        date_range = st.select_slider(
            "Date Range",
            options=pd.date_range("2017-01-01", "2018-08-31", freq="MS").strftime("%Y-%m").tolist(),
            value=("2017-01", "2018-08"),
        )

    # Build filtered query
    state_filter = "'" + "','".join(selected_states) + "'" if selected_states else "'SP'"
    cat_filter = "'" + "','".join(selected_cats) + "'" if selected_cats else "'health_beauty'"

    filtered_from = f"""
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN products p ON oi.product_id = p.product_id
        LEFT JOIN {REVIEWS} r ON o.order_id = r.order_id
        WHERE o.order_status = 'delivered'
          AND c.customer_state IN ({state_filter})
          AND COALESCE(p.product_category_name_english, 'uncategorized') IN ({cat_filter})
          AND strftime('%Y-%m', o.order_purchase_timestamp) >= '{date_range[0]}'
          AND strftime('%Y-%m', o.order_purchase_timestamp) <= '{date_range[1]}'
    """

    filtered_df = run_query(f"""
        SELECT
            strftime('%Y-%m', o.order_purchase_timestamp) AS month,
            c.customer_state AS state,
            COALESCE(p.product_category_name_english, 'uncategorized') AS category,
            ROUND(SUM(oi.price + oi.freight_value), 2) AS revenue,
            COUNT(DISTINCT o.order_id) AS orders,
            ROUND(AVG(r.review_score), 2) AS avg_review
        {filtered_from}
        GROUP BY month, state, category
        ORDER BY month
    """)

    if filtered_df.empty:
        st.info("No data for the selected filters. Try adjusting your selection.")
    else:
        # KPIs for filtered data. Orders are counted once here, even when an
        # order has items in two of the selected categories.
        fk = run_query(f"""
            SELECT COUNT(*) AS orders, AVG(review_score) AS avg_review
            FROM (SELECT DISTINCT o.order_id, r.review_score {filtered_from})
        """).iloc[0]
        fk1, fk2, fk3, fk4 = st.columns(4)
        fk1.metric("Filtered Revenue", f"R$ {filtered_df['revenue'].sum():,.0f}")
        fk2.metric("Filtered Orders", f"{int(fk['orders']):,}")
        fk3.metric("Avg Review", f"⭐ {fk['avg_review']:.2f}")
        fk4.metric("Table Rows", f"{len(filtered_df):,}")

        st.divider()

        col_left, col_right = st.columns(2)

        with col_left:
            # Revenue by month (filtered)
            monthly = filtered_df.groupby("month").agg({"revenue": "sum", "orders": "sum"}).reset_index()
            fig_filt = px.bar(
                monthly, x="month", y="revenue",
                color_discrete_sequence=[COLORS["primary"]],
                title="Filtered Revenue Trend",
            )
            fig_filt.update_layout(
                template=PLOTLY_TEMPLATE, height=380,
                margin=dict(t=50, b=40),
            )
            st.plotly_chart(fig_filt, use_container_width=True)

        with col_right:
            # Revenue by category (filtered)
            by_cat = filtered_df.groupby("category")["revenue"].sum().reset_index().sort_values("revenue", ascending=True)
            fig_filt2 = px.bar(
                by_cat, x="revenue", y="category", orientation="h",
                color_discrete_sequence=[COLORS["secondary"]],
                title="Revenue by Category (Filtered)",
            )
            fig_filt2.update_layout(
                template=PLOTLY_TEMPLATE, height=380,
                margin=dict(t=50, b=40),
            )
            st.plotly_chart(fig_filt2, use_container_width=True)

        # Raw data table + download
        st.markdown("##### 📋 Raw Data Table")
        st.dataframe(
            filtered_df.style.format({
                "revenue": "R$ {:,.2f}",
                "avg_review": "{:.2f}",
            }),
            use_container_width=True,
            height=300,
        )

        csv = filtered_df.to_csv(index=False)
        st.download_button(
            label="📥 Download Filtered Data as CSV",
            data=csv,
            file_name="bharatcommerce_filtered_data.csv",
            mime="text/csv",
        )


# ── Footer ───────────────────────────────────────────────────
st.divider()
st.markdown(
    "<div style='text-align:center; color:#888; font-size:0.85rem;'>"
    "BharatCommerce BI Dashboard | Built with Python, SQL, Streamlit & Plotly | "
    "Data: Olist Brazilian E-Commerce Dataset (Kaggle)"
    "</div>",
    unsafe_allow_html=True,
)