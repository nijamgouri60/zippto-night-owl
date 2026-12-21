-- M1 Data Quality & Cleaning Pipeline (DuckDB SQL)
-- Single source of truth for M2 (unit economics), M3 (12 questions), M4 (experiment), and M5 (dashboard).

CREATE OR REPLACE TABLE raw_orders AS
SELECT
    TRIM(order_id)                                   AS order_id,
    TRIM(customer_id)                                AS customer_id,
    TRIM(store_id)                                   AS store_id,
    TRIM(rider_id)                                   AS rider_id,
    city                                             AS city_raw,
    TRIM(created_at)                                 AS created_at_raw,
    TRIM(source_system)                              AS source_system,
    TRIM(status)                                     AS status,
    CAST(gmv AS DOUBLE)                              AS gmv,
    CAST(discount AS DOUBLE)                         AS discount,
    CAST(delivery_fee AS DOUBLE)                     AS delivery_fee,
    NULLIF(TRIM(promo_code), '')                     AS promo_code,
    CAST(promised_minutes AS INTEGER)                AS promised_minutes,
    TRY_CAST(NULLIF(TRIM(delivered_minutes), '') AS DOUBLE) AS delivered_minutes,
    LOWER(TRIM(is_test)) = 'true'                    AS is_test
FROM read_csv('data/raw/orders.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE dim_stores AS
SELECT
    TRIM(store_id)                                   AS store_id,
    TRIM(city)                                       AS city,
    CAST(night_enabled AS BOOLEAN)                   AS night_enabled
FROM read_csv_auto('data/raw/stores.csv');

CREATE OR REPLACE TABLE dim_rider_cost AS
SELECT
    CAST(hour AS INTEGER)                            AS hour_ist,
    CAST(rider_cost_per_order AS DOUBLE)             AS rider_cost_per_order
FROM read_csv_auto('data/raw/cost_rider_by_hour.csv');

CREATE OR REPLACE TABLE dim_experiment AS
SELECT
    TRIM(customer_id)                                AS customer_id,
    TRIM(experiment_group)                           AS experiment_group,
    CAST(assigned_at AS DATE)                        AS assigned_at
FROM read_csv_auto('data/raw/experiment_assignment.csv');

CREATE OR REPLACE TABLE dim_customers AS
SELECT
    TRIM(customer_id)                                AS customer_id,
    TRIM(city)                                       AS city,
    CAST(signup_date AS DATE)                        AS signup_date
FROM read_csv_auto('data/raw/customers.csv');

-- Step 1: Parse UTC/IST timestamps to IST & canonicalize city names
CREATE OR REPLACE TABLE orders_standardized AS
SELECT
    *,
    RIGHT(created_at_raw, 1) = 'Z'                   AS is_utc_raw,
    CASE
        WHEN RIGHT(created_at_raw, 1) = 'Z'
            THEN CAST(strptime(created_at_raw, '%Y-%m-%dT%H:%M:%SZ') AS TIMESTAMP) + INTERVAL 330 MINUTE
        ELSE CAST(strptime(created_at_raw, '%Y-%m-%d %H:%M:%S') AS TIMESTAMP)
    END                                              AS ts_ist,
    CASE LOWER(TRIM(city_raw))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr'       THEN 'Bengaluru'
        WHEN 'mumbai'    THEN 'Mumbai'
        WHEN 'bombay'    THEN 'Mumbai'
        WHEN 'gurugram'  THEN 'Gurugram'
        WHEN 'gurgaon'   THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd'       THEN 'Hyderabad'
        ELSE NULL
    END                                              AS city_clean,
    REGEXP_REPLACE(order_id, '-R$', '')              AS base_order_id
FROM raw_orders;

-- Step 2: Deduplicate on order_id (prefer canonical 'app' IST row when both exist)
CREATE OR REPLACE TABLE orders_dedup AS
SELECT * EXCLUDE (rn)
FROM (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, created_at_raw
        ) AS rn
    FROM orders_standardized
)
WHERE rn = 1;

-- Step 3: Remove test orders
CREATE OR REPLACE TABLE orders_no_test AS
SELECT *
FROM orders_dedup
WHERE is_test = FALSE;

-- Step 4a: Separate cancelled orders (kept for audit trail, excluded from delivered KPIs)
CREATE OR REPLACE TABLE cancelled_clean AS
SELECT *
FROM orders_no_test
WHERE status = 'CANCELLED';

-- Step 4b: Separate refund rows and link back to original delivered order's timestamp
CREATE OR REPLACE TABLE refunds_clean AS
SELECT
    r.order_id                                       AS refund_order_id,
    r.base_order_id                                  AS order_id,
    r.gmv                                            AS refund_gmv,
    r.ts_ist                                         AS refund_ts_ist,
    r.is_utc_raw                                     AS refund_is_utc_raw,
    d.ts_ist                                         AS order_ts_ist,
    CAST(d.ts_ist AS DATE)                           AS order_date_ist,
    EXTRACT(HOUR FROM d.ts_ist)::INTEGER             AS hour_ist,
    (EXTRACT(HOUR FROM d.ts_ist) < 4)                AS is_night,
    (d.ts_ist >= TIMESTAMP '2026-09-28 00:00:00')    AS is_post_launch,
    d.city_clean                                     AS city_clean,
    d.store_id                                       AS store_id,
    d.customer_id                                    AS customer_id
FROM orders_no_test r
LEFT JOIN (
    SELECT order_id, ts_ist, city_clean, store_id, customer_id
    FROM orders_no_test
    WHERE status = 'DELIVERED'
) d ON r.base_order_id = d.order_id
WHERE r.status = 'REFUNDED';

-- Step 5: Aggregate refunds per original order_id
CREATE OR REPLACE TABLE refunds_by_order AS
SELECT
    order_id,
    COUNT(*)                                         AS refund_count,
    SUM(refund_gmv)                                  AS refund_gmv
FROM refunds_clean
GROUP BY order_id;

-- Step 6: Build complete store-nights calendar (including any 0-order store-nights)
CREATE OR REPLACE TABLE store_nights AS
WITH dates AS (
    SELECT CAST(d AS DATE) AS night_date
    FROM generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) AS t(d)
),
night_orders_per_sn AS (
    SELECT
        store_id,
        CAST(ts_ist AS DATE) AS night_date,
        COUNT(*)             AS night_orders
    FROM orders_no_test
    WHERE status = 'DELIVERED'
      AND ts_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM ts_ist) < 4
    GROUP BY store_id, CAST(ts_ist AS DATE)
)
SELECT
    s.store_id,
    s.city,
    d.night_date,
    COALESCE(n.night_orders, 0)                      AS night_orders,
    2300.0                                           AS store_night_cost,
    CASE
        WHEN COALESCE(n.night_orders, 0) > 0 THEN 2300.0 / n.night_orders
        ELSE NULL
    END                                              AS cost_per_order_sn
FROM dim_stores s
CROSS JOIN dates d
LEFT JOIN night_orders_per_sn n
    ON s.store_id = n.store_id AND d.night_date = n.night_date
WHERE s.night_enabled = TRUE;

-- Step 7: Final cleaned delivered orders table (single source of truth)
CREATE OR REPLACE TABLE orders_delivered_clean AS
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city_clean,
    o.city_raw,
    o.source_system,
    o.is_utc_raw,
    o.ts_ist,
    CAST(o.ts_ist AS DATE)                           AS order_date_ist,
    EXTRACT(HOUR FROM o.ts_ist)::INTEGER             AS hour_ist,
    CASE
        WHEN EXTRACT(HOUR FROM o.ts_ist) < 4  THEN '00-04'
        WHEN EXTRACT(HOUR FROM o.ts_ist) < 8  THEN '04-08'
        WHEN EXTRACT(HOUR FROM o.ts_ist) < 12 THEN '08-12'
        WHEN EXTRACT(HOUR FROM o.ts_ist) < 16 THEN '12-16'
        WHEN EXTRACT(HOUR FROM o.ts_ist) < 20 THEN '16-20'
        ELSE '20-24'
    END                                              AS hour_band,
    (EXTRACT(HOUR FROM o.ts_ist) < 4)                AS is_night,
    (o.ts_ist >= TIMESTAMP '2026-09-28 00:00:00')    AS is_post_launch,
    (FLOOR(DATEDIFF('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE)) / 7)::INTEGER + 1) AS week_num,
    CASE
        WHEN o.ts_ist >= TIMESTAMP '2026-09-28 00:00:00'
            THEN (FLOOR(DATEDIFF('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE)) / 7)::INTEGER + 1) - 8
        ELSE NULL
    END                                              AS launch_week,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.promo_code,
    o.promised_minutes,
    o.delivered_minutes,
    (o.delivered_minutes <= o.promised_minutes)      AS is_on_time,
    s.night_enabled,
    e.experiment_group,
    rc.rider_cost_per_order                          AS rider_cost,
    7.0                                              AS packaging_cost,
    CASE
        WHEN o.ts_ist >= TIMESTAMP '2026-09-28 00:00:00' AND EXTRACT(HOUR FROM o.ts_ist) < 4
            THEN COALESCE(sn.cost_per_order_sn, 0.0)
        ELSE 0.0
    END                                              AS night_store_cost_share,
    COALESCE(rf.refund_gmv, 0.0)                     AS refund_gmv,
    (COALESCE(rf.refund_count, 0) > 0)               AS is_refunded,
    o.gmv + COALESCE(rf.refund_gmv, 0.0)             AS net_gmv,
    -- Margin formula from cost_sheet.json: 22% * (GMV - discount) + delivery_fee
    0.22 * (o.gmv - o.discount) + o.delivery_fee     AS net_revenue,
    0.22 * (o.gmv + COALESCE(rf.refund_gmv, 0.0) - o.discount) + o.delivery_fee AS net_revenue_after_refund_margin
FROM orders_no_test o
JOIN dim_stores s ON o.store_id = s.store_id
JOIN dim_rider_cost rc ON EXTRACT(HOUR FROM o.ts_ist)::INTEGER = rc.hour_ist
JOIN dim_experiment e ON o.customer_id = e.customer_id
LEFT JOIN refunds_by_order rf ON o.order_id = rf.order_id
LEFT JOIN store_nights sn
    ON o.store_id = sn.store_id
   AND CAST(o.ts_ist AS DATE) = sn.night_date
   AND EXTRACT(HOUR FROM o.ts_ist) < 4
WHERE o.status = 'DELIVERED';