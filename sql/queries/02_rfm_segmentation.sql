-- ============================================================
-- BharatCommerce — Query 02: RFM Customer Groups
-- ============================================================
-- Business Question:
--   How recently, how often and how much do customers buy?
--
-- SQL Concepts Used:
--   ✓ Multiple CTEs — 3 chained steps
--   ✓ Window Function: PERCENT_RANK() — equal spend gets equal rank
--   ✓ CASE WHEN — group logic
--   ✓ Multi-table JOIN — orders + order_items + customers
--   ✓ Aggregation — COUNT(DISTINCT), SUM, julianday()
--
-- Why frequency is the real order count and not NTILE(5):
--   97% of customers ordered exactly once. NTILE(5) splits those
--   ties at random into scores 1 to 5, so one-time buyers end up
--   labelled as loyal. Only two values are useful here: one order,
--   or more than one.
--
-- IMPORTANT: We use customer_unique_id, NOT customer_id.
--   The same person can have multiple customer_id values
--   across different orders. customer_unique_id is the
--   true unique identifier for a person.
-- ============================================================

WITH last_day AS (
    -- Recency is counted back from the last delivered order in the data
    SELECT MAX(order_purchase_timestamp) AS last_order
    FROM orders
    WHERE order_status = 'delivered'
),

rfm_raw AS (
    -- Step 1: Raw values per customer
    -- Recency   = days since the customer's last order
    -- Frequency = number of distinct orders
    -- Monetary  = total spent (price + freight)
    SELECT
        c.customer_unique_id,
        CAST(
            julianday((SELECT last_order FROM last_day))
            - julianday(MAX(o.order_purchase_timestamp))
        AS INTEGER) AS recency_days,
        COUNT(DISTINCT o.order_id) AS frequency,
        ROUND(SUM(oi.price + oi.freight_value), 2) AS monetary
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
),

rfm_flags AS (
    -- Step 2: One yes/no answer per dimension
    SELECT
        customer_unique_id,
        recency_days,
        frequency,
        monetary,
        recency_days <= 180 AS is_recent,
        frequency > 1 AS is_repeat,
        PERCENT_RANK() OVER (ORDER BY monetary) >= 0.8 AS is_top_fifth_spend
    FROM rfm_raw
)

-- Step 3: Name each group by what is true of everyone in it
SELECT
    customer_unique_id,
    recency_days,
    frequency,
    monetary,
    CASE
        WHEN is_repeat AND is_recent THEN 'Repeat, last 180 days'
        WHEN is_repeat THEN 'Repeat, older'
        WHEN is_recent AND is_top_fifth_spend THEN 'One order, last 180 days, high spend'
        WHEN is_recent THEN 'One order, last 180 days'
        WHEN is_top_fifth_spend THEN 'One order, older, high spend'
        ELSE 'One order, older'
    END AS segment
FROM rfm_flags
ORDER BY monetary DESC, customer_unique_id;
