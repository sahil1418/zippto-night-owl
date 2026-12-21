SET TimeZone='Asia/Kolkata';
CREATE TABLE src AS SELECT * FROM read_csv('raw/orders.csv',types={'created_at':'VARCHAR','gmv':'DECIMAL(14,2)','discount':'DECIMAL(14,2)','delivery_fee':'DECIMAL(14,2)'});
CREATE TABLE stores AS FROM 'raw/stores.csv';
CREATE TABLE users AS SELECT * FROM 'raw/customers.csv' JOIN 'raw/experiment_assignment.csv' USING(customer_id);
CREATE TABLE normalized AS
SELECT o.* EXCLUDE(city,created_at,source_system), s.city,
CASE WHEN ends_with(created_at,'Z') THEN created_at::TIMESTAMPTZ::TIMESTAMP ELSE created_at::TIMESTAMP END AS ist
FROM src o LEFT JOIN stores s USING(store_id);
CREATE TABLE events AS SELECT DISTINCT * FROM normalized;
CREATE TABLE costs AS SELECT gross_margin_on_goods::DECIMAL(4,2) AS rate, packaging_cost_per_order AS pack,night_store_cost_per_store_per_night_inr AS fixed FROM 'raw/cost_sheet.json';
CREATE TABLE orders AS
SELECT e.*, ist::date AS dt, date_trunc('week',ist)::date AS wk,hour(ist) AS hr,
CASE WHEN hr<4 THEN 'Night' ELSE 'Day' END AS band,
coalesce(-r.gmv,0) AS refund, e.gmv-refund AS net_gmv,
delivered_minutes<=promised_minutes AS timely,experiment_group AS arm,
rate*(e.gmv-e.discount)+delivery_fee AS rev, rider_cost_per_order AS rider,pack,rev-rider-pack AS variable_cm
FROM events e LEFT JOIN (SELECT order_id,gmv FROM events WHERE status='REFUNDED') r ON r.order_id=e.order_id||'-R'
JOIN users u ON u.customer_id=e.customer_id
JOIN 'raw/cost_rider_by_hour.csv' h ON hour(ist)=h.hour CROSS JOIN costs
WHERE e.status='DELIVERED' AND NOT e.is_test;
CREATE TABLE post AS FROM orders WHERE dt>=DATE '2026-09-28';
CREATE TABLE nights AS
WITH calendar AS (SELECT unnest(generate_series(DATE '2026-09-28',DATE '2026-11-22',interval 1 day))::date dt)
SELECT store_id, city, dt, fixed,coalesce(n,0) n FROM stores CROSS JOIN calendar CROSS JOIN costs
LEFT JOIN (SELECT store_id,dt,count(*) n FROM post WHERE band='Night' GROUP BY ALL) USING(store_id,dt)
WHERE night_enabled;
-- Keep idle cost as a zero-order ledger entry.
CREATE TABLE ledger AS
SELECT city,band,store_id,dt,wk,hr,arm,customer_id,1 AS qty,gmv,refund,discount,delivery_fee,rev,rider,pack,
coalesce(fixed/nullif(n,0),0) AS overhead,variable_cm-overhead AS cm,timely::int AS ot
FROM post LEFT JOIN nights USING(store_id,dt,city) WHERE band='Night'
UNION ALL SELECT city,band,store_id,dt,wk,hr,arm,customer_id,1,gmv,refund,discount,delivery_fee,rev,rider,pack,0,variable_cm,timely::int FROM post WHERE band='Day'
UNION ALL SELECT city,'Night',store_id,dt,date_trunc('week',dt),NULL,NULL,NULL,0,0,0,0,0,0,0,0,fixed,-fixed,0 FROM nights WHERE n=0;
