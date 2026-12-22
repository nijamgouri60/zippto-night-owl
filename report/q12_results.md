# M3: The 12 Business Questions (SQL Outputs)

## Q1
| delivered_orders_16w |
| --- |
| 316981 |

```sql
-- How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders_16w
FROM orders_delivered_clean;
```

## Q2
| city_clean | gross_gmv | refund_gmv | net_gmv | city_rank |
| --- | --- | --- | --- | --- |
| Bengaluru | 32768928.7 | -645156.96 | 32123771.74 | 1 |
| Mumbai | 29750190.0 | -586162.51 | 29164027.49 | 2 |
| Gurugram | 17351666.92 | -334294.26 | 17017372.66 | 3 |
| Hyderabad | 17133019.82 | -317167.3 | 16815852.52 | 4 |

```sql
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
```

## Q3
| total_orders_post_launch | night_orders | day_orders | night_order_share_pct |
| --- | --- | --- | --- |
| 173726.0 | 29343.0 | 144383.0 | 16.8904 |

```sql
-- Share of orders since launch that are night orders (%).
SELECT
    COUNT(*) AS total_orders_post_launch,
    COUNT(*) FILTER (WHERE is_night) AS night_orders,
    COUNT(*) FILTER (WHERE NOT is_night) AS day_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 4) AS night_order_share_pct
FROM orders_delivered_clean
WHERE is_post_launch = TRUE;
```

## Q4
| period | orders | aov_gmv | avg_net_gmv |
| --- | --- | --- | --- |
| Night (00-04 IST) | 29343 | 475.08 | 462.16 |
| Day (04-24 IST) | 144383 | 575.3 | 564.89 |

```sql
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
```

## Q5
| period | orders | on_time_pct_lte | on_time_pct_lt | avg_delivered_min | avg_promised_min |
| --- | --- | --- | --- | --- | --- |
| Night (00-04 IST) | 29343 | 80.3122 | 71.6593 | 12.51 | 15.0 |
| Day (04-24 IST) | 144383 | 66.584 | 55.625 | 9.12 | 10.0 |

```sql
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
```

## Q6
| period | orders | avg_net_revenue | avg_rider_cost | avg_packaging_cost | avg_night_store_cost | contribution_margin_per_order | cm_per_order_incl_refund_adj |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Night (00-04 IST) | 29343 | 113.71 | 58.0 | 7.0 | 70.23 | -21.52 | -24.36 |
| Day (04-24 IST) | 144383 | 138.99 | 34.81 | 7.0 | 0.0 | 97.17 | 94.88 |

```sql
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
```

## Q7
| city_clean | night_orders | avg_gmv | avg_net_revenue | avg_rider_cost | avg_packaging_cost | avg_night_store_cost | contribution_margin_per_night_order |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Hyderabad | 5061 | 478.21 | 114.65 | 58.0 | 7.0 | 101.8 | -52.14 |
| Gurugram | 5239 | 471.39 | 112.68 | 58.0 | 7.0 | 98.34 | -50.65 |
| Mumbai | 8973 | 472.94 | 113.01 | 58.0 | 7.0 | 57.42 | -9.41 |
| Bengaluru | 10070 | 477.32 | 114.39 | 58.0 | 7.0 | 51.16 | -1.77 |

```sql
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
```

## Q8
| night_customers | repeat_night_customers | night_repeat_rate_pct |
| --- | --- | --- |
| 8968.0 | 7687.0 | 85.7159 |

```sql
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
```

## Q9
| period | gross_gmv | refunded_gmv | refund_rate_gmv_pct | refund_rate_orders_pct |
| --- | --- | --- | --- | --- |
| Night (00-04 IST) | 13940154.26 | 378998.28 | 2.7188 | 4.6246 |
| Day (04-24 IST) | 83063651.18 | 1503782.75 | 1.8104 | 2.992 |

```sql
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
```

## Q10
| duplicate_rows_removed |
| --- |
| 3702 |

```sql
-- How many duplicate order rows did you remove?
SELECT
    (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM orders_dedup) AS duplicate_rows_removed;
```

## Q11
| raw_utc_rows |
| --- |
| 102224 |

```sql
-- How many raw rows have timestamps stamped in UTC?
SELECT
    COUNT(*) AS raw_utc_rows
FROM orders_standardized
WHERE is_utc_raw = TRUE;
```

## Q12
| experiment_group | assigned_users | night_orders | orders_per_assigned_user | pct_lift_vs_control |
| --- | --- | --- | --- | --- |
| free_delivery | 21098 | 15754 | 0.746706 | 14.855 |
| control | 20902 | 13589 | 0.650129 | 0.0 |

```sql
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
```
