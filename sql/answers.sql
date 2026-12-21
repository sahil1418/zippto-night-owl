-- 01 | Delivered orders after cleaning, all 16 weeks
SELECT count(*) AS delivered_orders
FROM orders;

-- 02 | Net GMV by city since launch, ranked (INR)
SELECT city, sum(net_gmv) AS net_gmv
FROM post
GROUP BY city
ORDER BY net_gmv DESC;

-- 03 | Night share of orders since launch (%)
SELECT 100.0 * avg((band = 'Night')::INT) AS night_share_pct
FROM post;

-- 04 | Average order value since launch (INR)
SELECT band, avg(gmv) AS aov
FROM post
GROUP BY band ORDER BY band DESC;

-- 05 | Delivered within the promised minutes since launch (%)
SELECT band, 100.0 * avg(on_time::INT) AS on_time_pct
FROM post
GROUP BY band ORDER BY band DESC;

-- 06 | Contribution margin per order since launch, all store-nights included (INR)
SELECT band, sum(cm) / sum(qty) AS cm_per_order
FROM ledger
GROUP BY band ORDER BY band DESC;

-- 07 | City with the most negative contribution margin per night order (INR)
SELECT city, sum(cm) / sum(qty) AS cm_per_night_order
FROM ledger
WHERE band = 'Night'
GROUP BY city ORDER BY cm_per_night_order
LIMIT 1;

-- 08 | Night repeat rate: buyers with 2+ night orders since launch (%)
SELECT 100.0 * avg((n >= 2)::INT) AS repeat_pct
FROM (SELECT customer_id, count(*) AS n
      FROM post WHERE band = 'Night' GROUP BY customer_id);

-- 09 | Refunded GMV as a share of GMV since launch (%)
SELECT band, 100.0 * sum(refund) / sum(gmv) AS refund_pct
FROM post
GROUP BY band ORDER BY band DESC;

-- 10 | Duplicate order rows removed
SELECT (SELECT count(*) FROM src) - (SELECT count(*) FROM events) AS duplicate_rows;

-- 11 | Raw rows stamped in UTC
SELECT count(*) AS utc_rows
FROM src
WHERE ends_with(created_at, 'Z');

-- 12 | Night orders per ASSIGNED user since launch, and relative lift (%)
WITH rates AS (
  SELECT u.experiment_group,
         count(p.order_id) * 1.0 / count(DISTINCT u.customer_id) AS per_user
  FROM users u
  LEFT JOIN post p ON p.customer_id = u.customer_id AND p.band = 'Night'
  GROUP BY u.experiment_group
)
SELECT max(per_user) FILTER (WHERE experiment_group = 'free_delivery') AS free_delivery,
       max(per_user) FILTER (WHERE experiment_group = 'control')       AS control,
       100.0 * (free_delivery / control - 1)                           AS lift_pct
FROM rates;
