-- Zippto Night Owl: raw files -> cleaned facts -> contribution ledger (DuckDB)
-- Run through `python -m nightowl.pipeline`, which sets ${RAW} to the raw data folder.
SET TimeZone = 'Asia/Kolkata';

------------------------------------------------------------------ 1. Load as-is
-- created_at stays text: the trailing Z is the only reliable marker of UTC.
CREATE TABLE src AS
SELECT * FROM read_csv('${RAW}/orders.csv', types = {
  'created_at': 'VARCHAR', 'gmv': 'DECIMAL(14,2)',
  'discount': 'DECIMAL(14,2)', 'delivery_fee': 'DECIMAL(14,2)'});
CREATE TABLE stores     AS FROM read_csv('${RAW}/stores.csv');
CREATE TABLE riders     AS FROM read_csv('${RAW}/riders.csv');
CREATE TABLE rider_cost AS FROM read_csv('${RAW}/cost_rider_by_hour.csv');
CREATE TABLE users AS
SELECT * FROM read_csv('${RAW}/customers.csv') c
JOIN read_csv('${RAW}/experiment_assignment.csv') x USING (customer_id);
CREATE TABLE costs AS
SELECT gross_margin_on_goods::DECIMAL(4,2)     AS margin_rate,
       packaging_cost_per_order                AS packaging,
       night_store_cost_per_store_per_night_inr AS night_store_cost
FROM read_json_auto('${RAW}/cost_sheet.json');

--------------------------------------------- 2. Normalise, THEN de-duplicate
-- 2,569 of 3,702 duplicate rows differ only in timestamp format or city
-- spelling, so DISTINCT on the raw rows would miss them.
CREATE TABLE normalized AS
SELECT o.* EXCLUDE (city, created_at, source_system),
       s.city,
       CASE WHEN ends_with(created_at, 'Z')
            THEN created_at::TIMESTAMPTZ::TIMESTAMP      -- UTC -> IST
            ELSE created_at::TIMESTAMP END AS ist        -- already IST
FROM src o LEFT JOIN stores s USING (store_id);

CREATE TABLE events AS SELECT DISTINCT * FROM normalized;

------------------------------------- 3. One row per cleaned, delivered order
-- Refunds are negative rows with id '<order>-R'. They attach to the parent, so a
-- refund booked at 07:00 for a 01:00 order still counts as a night refund.
CREATE TABLE orders AS
WITH refunds AS (
  SELECT regexp_replace(order_id, '-R$', '') AS order_id, -gmv AS refund
  FROM events WHERE status = 'REFUNDED'
)
SELECT e.*,
       ist::DATE                              AS dt,
       date_trunc('week', ist)::DATE          AS wk,
       hour(ist)                              AS hr,
       CASE WHEN hour(ist) < 4 THEN 'Night' ELSE 'Day' END AS band,
       coalesce(r.refund, 0)                  AS refund,
       e.gmv - coalesce(r.refund, 0)          AS net_gmv,
       delivered_minutes <= promised_minutes  AS on_time,
       u.experiment_group                     AS arm,
       c.margin_rate * (e.gmv - e.discount)   AS goods_margin,
       c.margin_rate * (e.gmv - e.discount) + e.delivery_fee AS net_revenue,
       h.rider_cost_per_order                 AS rider,
       c.packaging,
       c.margin_rate * (e.gmv - e.discount) + e.delivery_fee
         - h.rider_cost_per_order - c.packaging AS variable_cm
FROM events e
LEFT JOIN refunds r ON r.order_id = e.order_id
JOIN users u        ON u.customer_id = e.customer_id
JOIN rider_cost h   ON h.hour = hour(ist)
CROSS JOIN costs c
WHERE e.status = 'DELIVERED' AND NOT e.is_test;

CREATE TABLE post AS FROM orders WHERE ist >= TIMESTAMP '2026-09-28 00:00:00';

--------------------- 4. Every enabled store-night, including any with no orders
CREATE TABLE store_nights AS
WITH calendar AS (
  SELECT unnest(generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY))::DATE AS dt
), demand AS (
  SELECT store_id, dt, count(*) AS n, sum(variable_cm) AS variable_cm
  FROM post WHERE band = 'Night' GROUP BY ALL
)
SELECT s.store_id, s.city, k.dt, c.night_store_cost AS fixed,
       coalesce(d.n, 0) AS n, coalesce(d.variable_cm, 0) AS variable_cm
FROM stores s CROSS JOIN calendar k CROSS JOIN costs c
LEFT JOIN demand d ON d.store_id = s.store_id AND d.dt = k.dt
WHERE s.night_enabled;

----------------------------------------------------- 5. Contribution ledger
-- Store cost is shared across that store-night's orders. An idle store-night
-- becomes a zero-order row, so its cost can never drop out of the total.
CREATE TABLE ledger AS
SELECT p.city, p.band, p.store_id, p.dt, p.wk, p.hr, p.arm, p.customer_id, 1 AS qty,
       p.gmv, p.refund, p.discount, p.goods_margin, p.delivery_fee AS fee, p.net_revenue,
       p.rider, p.packaging, p.variable_cm,
       coalesce(n.fixed / n.n, 0)                 AS store_cost,
       p.variable_cm - coalesce(n.fixed / n.n, 0) AS cm,
       p.on_time::INT                             AS on_time,
       p.delivered_minutes
FROM post p
LEFT JOIN store_nights n ON p.band = 'Night' AND n.store_id = p.store_id AND n.dt = p.dt
UNION ALL
SELECT city, 'Night', store_id, dt, date_trunc('week', dt)::DATE, NULL, NULL, NULL, 0,
       0, 0, 0, 0, 0, 0, 0, 0, 0, fixed, -fixed, 0, NULL
FROM store_nights WHERE n = 0;
