# 📊 BharatCommerce — E-Commerce Business Intelligence Dashboard

**SQL and Python on 96,478 delivered orders from a public Brazilian shop dataset.**

🔗 **[Live Dashboard](https://bharatcommerce.streamlit.app)** · Built with Python · SQL · Streamlit · Plotly

![Dashboard Preview](assets/executive_summary.png)

---

## What It Is

Ten SQL queries over 8 linked tables, and a Streamlit dashboard with 5 tabs that shows the results. The data is the public Olist dataset: real orders placed in Brazil between September 2016 and August 2018.

The dashboard may be asleep when you open it. Press the button to wake it.

---

## Key Findings

Every number is calculated from the raw files. The dashboard shows the same figures.

| Finding | Numbers |
|---|---|
| Few customers order again | 2,801 of 93,358 customers (3.0%) ordered more than once. 829 of them placed the second order on the same day as the first. |
| Customers are concentrated in three states | São Paulo, Rio de Janeiro and Minas Gerais have 66.5% of customers and bring in 62.5% of revenue. |
| Late orders get lower ratings | Orders that arrived after the promised date average 2.27 stars, the rest 4.29. This shows a link, not a proven cause. |
| Growth levelled off in 2018 | Monthly revenue grew 8.5x from January 2017 to January 2018, then stayed between R$ 0.97M and R$ 1.13M until August 2018. |

**How they are counted**
- Only delivered orders count: 96,478 of the 99,441 in the data.
- A customer is a `customer_unique_id`. The dataset gives the same person a new `customer_id` for each order.
- Late means after the promised date. That is 6.8% of deliveries.
- Revenue is price plus freight.

**Correction, December 2026.** Earlier versions grouped customers into "Champions", "Loyal" and "At Risk". Those labels were wrong: 97% of customers ordered once, and the scoring split those ties at random, so about 96% of the "Loyal" group had a single order. The groups now use the real order count.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Database | SQLite (CTEs, window functions, joins) |
| Language | Python 3.10+ |
| Data loading | Pandas |
| Dashboard | Streamlit, Plotly |
| Statistics | SciPy (linear regression) |
| Deployment | Streamlit Cloud |

---

## Dashboard — 5 Tabs

### Tab 1: Executive Summary
Revenue, orders, reviews and customers at a glance, monthly revenue and orders, revenue by state and by product category.

### Tab 2: Customer Intelligence
Customers by state, customers grouped by how recently, how often and how much they buy (RFM), and a cohort table showing how many order again in each of the next six months.

### Tab 3: Operations
Delivery time and late rate by state, and review scores by how early or late the order arrived, with a regression line.

### Tab 4: Seller Scorecard
Share of revenue by seller group, and the ten lowest-rated sellers with 10 or more orders.

### Tab 5: Deep Dive
Filter by state, category and date, then download the result as CSV.

---

## SQL Queries — 10 Business Questions

All queries are in [`/sql/queries/`](sql/queries/).

| Query | Business Question | SQL Concepts |
|-------|------------------|-------------|
| [01_revenue_trend.sql](sql/queries/01_revenue_trend.sql) | Monthly revenue trend & seasonality | CTE, LAG() window function |
| [02_rfm_segmentation.sql](sql/queries/02_rfm_segmentation.sql) | Customer groups (RFM) | PERCENT_RANK(), chained CTEs, CASE WHEN |
| [03_product_performance.sql](sql/queries/03_product_performance.sql) | Category rankings & Pareto analysis | RANK(), DENSE_RANK(), cumulative SUM |
| [04_delivery_performance.sql](sql/queries/04_delivery_performance.sql) | Delivery time & late rates by state | Date arithmetic, conditional aggregation |
| [05_seller_quality.sql](sql/queries/05_seller_quality.sql) | Seller scorecard & bottom performers | ROW_NUMBER(), composite scoring, 5 CTEs |
| [06_geographic_analysis.sql](sql/queries/06_geographic_analysis.sql) | Market tiers & growth opportunities | SUM() OVER(), scalar subqueries |
| [07_payment_analysis.sql](sql/queries/07_payment_analysis.sql) | Payment methods & installment impact | Pivot-style CASE WHEN, bucketing |
| [08_customer_retention.sql](sql/queries/08_customer_retention.sql) | Cohort retention matrix | MIN() OVER(), LEAD(), ROW_NUMBER() |
| [09_revenue_concentration.sql](sql/queries/09_revenue_concentration.sql) | Revenue concentration risk (Pareto) | Cumulative distribution, PERCENT_RANK() |
| [10_delivery_vs_reviews.sql](sql/queries/10_delivery_vs_reviews.sql) | Reviews for early, on-time and late orders | Bucketed aggregation, date arithmetic |

---

## Data Source

**Olist Brazilian E-Commerce Dataset** (Kaggle)
- 99,441 orders (96,478 delivered) | 3,095 sellers | 32,951 products
- 8 tables; delivered orders run from Sep 2016 to Aug 2018
- [Dataset Link](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)

---

## Project Structure

```
bharatcommerce/
├── data/
│   ├── raw/                  # Kaggle CSVs (gitignored)
│   └── bharatcommerce.db     # SQLite database (auto-built)
├── sql/
│   ├── schema.sql            # Table definitions with relationships
│   └── queries/              # 10 business question SQL files
├── src/
│   ├── setup_db.py           # Builds SQLite DB from CSVs
│   └── app.py                # Streamlit dashboard (5 tabs)
├── .streamlit/config.toml    # Dark theme config
├── requirements.txt
└── README.md
```

---

## How to Run Locally

```bash
# 1. Clone and setup
git clone https://github.com/errorboy4O4/bharatcommerce.git
cd bharatcommerce
python -m venv venv && venv\Scripts\activate  # Windows
pip install -r requirements.txt

# 2. Download dataset from Kaggle and extract CSVs to data/raw/
# https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

# 3. Build the database
python src/setup_db.py

# 4. Run the dashboard
streamlit run src/app.py
```

---

## Screenshots

<table>
<tr>
<td><img src="assets/executive_summary.png" alt="Executive Summary" width="400"/></td>
<td><img src="assets/customer_intelligence.png" alt="Customer Intelligence" width="400"/></td>
</tr>
<tr>
<td><img src="assets/operations.png" alt="Operations" width="400"/></td>
<td><img src="assets/seller_scorecard.png" alt="Seller Scorecard" width="400"/></td>
</tr>
</table>

---

## Author

**Kaushik Gaur** · [LinkedIn](https://www.linkedin.com/in/kaushik-gaur-007aab242/) · [GitHub](https://github.com/errorboy4O4)

---

*Part of a 3-project portfolio: [CricIQ](https://github.com/errorboy4O4/criciq) (ML + LLM) · [IndiaMandi](https://github.com/errorboy4O4/indiamandi) (crop price data, parked) · **BharatCommerce** (SQL + BI)*
