-- === Q1 ===
-- How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders_16w
FROM orders_delivered_clean;

-- === Q2 ===
-- Net GMV (GMV minus refunds) by city since launch, ranked.
SELECT
    city_clean,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refund_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM orders_delivered_clean
WHERE is_post_launch = TRUE
GROUP BY city_clean
ORDER BY net_gmv DESC;

-- === Q3 ===
-- Share of orders since launch that are night orders (%).
SELECT
    COUNT(*) AS total_orders_post_launch,
    COUNT(*) FILTER (WHERE is_night) AS night_orders,
    COUNT(*) FILTER (WHERE NOT is_night) AS day_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 4) AS night_order_share_pct
FROM orders_delivered_clean
WHERE is_post_launch = TRUE;

-- === Q4 ===
-- Average order value (GMV) of night and day orders since launch.
SELECT
    CASE WHEN is_night THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS period,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv,
    ROUND(AVG(net_gmv), 2) AS avg_net_gmv
FROM orders_delivered_clean
WHERE is_post_launch = TRUE
GROUP BY is_night
ORDER BY is_night DESC;

-- === Q5 ===
-- On-time % (delivered within promised minutes) for night and day orders since launch.
SELECT
    CASE WHEN is_night THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS period,
    COUNT(*) AS orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 4) AS on_time_pct_lte,
    ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes < promised_minutes) / COUNT(*), 4) AS on_time_pct_lt,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min
FROM orders_delivered_clean
WHERE is_post_launch = TRUE
GROUP BY is_night
ORDER BY is_night DESC;

-- === Q6 ===
-- Contribution margin per order for night and day orders since launch (incl. zero-order store-nights).
WITH store_cost_total AS (
    SELECT SUM(store_night_cost) AS total_night_store_cost
    FROM store_nights
)
SELECT
    CASE WHEN o.is_night THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS period,
    COUNT(*) AS orders,
    ROUND(AVG(o.net_revenue), 2) AS avg_net_revenue,
    ROUND(AVG(o.rider_cost), 2) AS avg_rider_cost,
    ROUND(AVG(o.packaging_cost), 2) AS avg_packaging_cost,
    ROUND(CASE WHEN o.is_night THEN MAX(s.total_night_store_cost) / COUNT(*) ELSE 0.0 END, 2) AS avg_night_store_cost,
    ROUND(
        AVG(o.net_revenue)
        - AVG(o.rider_cost)
        - AVG(o.packaging_cost)
        - CASE WHEN o.is_night THEN MAX(s.total_night_store_cost) / COUNT(*) ELSE 0.0 END,
        2
    ) AS contribution_margin_per_order,
    ROUND(
        AVG(o.net_revenue_after_refund_margin)
        - AVG(o.rider_cost)
        - AVG(o.packaging_cost)
        - CASE WHEN o.is_night THEN MAX(s.total_night_store_cost) / COUNT(*) ELSE 0.0 END,
        2
    ) AS cm_per_order_incl_refund_adj
FROM orders_delivered_clean o
CROSS JOIN store_cost_total s
WHERE o.is_post_launch = TRUE
GROUP BY o.is_night
ORDER BY o.is_night DESC;

-- === Q7 ===
-- Which city has the most negative contribution margin per night order?
WITH city_store_cost AS (
    SELECT city, SUM(store_night_cost) AS total_city_night_store_cost
    FROM store_nights
    GROUP BY city
)
SELECT
    o.city_clean,
    COUNT(*) AS night_orders,
    ROUND(AVG(o.gmv), 2) AS avg_gmv,
    ROUND(AVG(o.net_revenue), 2) AS avg_net_revenue,
    ROUND(AVG(o.rider_cost), 2) AS avg_rider_cost,
    ROUND(AVG(o.packaging_cost), 2) AS avg_packaging_cost,
    ROUND(MAX(c.total_city_night_store_cost) / COUNT(*), 2) AS avg_night_store_cost,
    ROUND(
        AVG(o.net_revenue) - AVG(o.rider_cost) - AVG(o.packaging_cost)
        - MAX(c.total_city_night_store_cost) / COUNT(*),
        2
    ) AS contribution_margin_per_night_order
FROM orders_delivered_clean o
JOIN city_store_cost c ON o.city_clean = c.city
WHERE o.is_post_launch = TRUE AND o.is_night = TRUE
GROUP BY o.city_clean
ORDER BY contribution_margin_per_night_order ASC;

-- === Q8 ===
-- Night repeat rate: of customers with >=1 night order since launch, what % placed 2 or more?
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_delivered_clean
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_night_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;

-- === Q9 ===
-- Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
SELECT
    CASE WHEN is_night THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS period,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(ABS(SUM(refund_gmv)), 2) AS refunded_gmv,
    ROUND(100.0 * ABS(SUM(refund_gmv)) / SUM(gmv), 4) AS refund_rate_gmv_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_refunded) / COUNT(*), 4) AS refund_rate_orders_pct
FROM orders_delivered_clean
WHERE is_post_launch = TRUE
GROUP BY is_night
ORDER BY is_night DESC;

-- === Q10 ===
-- How many duplicate order rows did you remove?
SELECT
    (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM orders_dedup) AS duplicate_rows_removed;

-- === Q11 ===
-- How many raw rows have timestamps stamped in UTC?
SELECT
    COUNT(*) AS raw_utc_rows
FROM orders_standardized
WHERE is_utc_raw = TRUE;

-- === Q12 ===
-- Experiment: night orders per assigned user in free_delivery vs control since launch, and % lift.
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM dim_experiment
    GROUP BY experiment_group
),
night_orders AS (
    SELECT experiment_group, COUNT(*) AS night_orders
    FROM orders_delivered_clean
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY experiment_group
),
rates AS (
    SELECT
        a.experiment_group,
        a.assigned_users,
        COALESCE(n.night_orders, 0) AS night_orders,
        COALESCE(n.night_orders, 0)::DOUBLE / a.assigned_users AS orders_per_assigned_user
    FROM assigned a
    LEFT JOIN night_orders n ON a.experiment_group = n.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(orders_per_assigned_user, 6) AS orders_per_assigned_user,
    ROUND(
        100.0 * (orders_per_assigned_user - (SELECT orders_per_assigned_user FROM rates WHERE experiment_group = 'control'))
        / (SELECT orders_per_assigned_user FROM rates WHERE experiment_group = 'control'),
        4
    ) AS pct_lift_vs_control
FROM rates
ORDER BY experiment_group DESC;