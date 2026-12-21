-- 01 Delivered orders · all weeks
SELECT count(*) AS delivered FROM orders;
-- 02 Net GMV by city · INR
SELECT city,sum(net_gmv) AS net_inr FROM post
GROUP BY city ORDER BY net_inr DESC;
-- 03 Night share · %
SELECT 100*avg((band='Night')::int) AS pct FROM post;
-- 04 Average basket · INR
SELECT band,avg(gmv) AS aov FROM post GROUP BY band ORDER BY band;
-- 05 On time · %
SELECT band,100*avg(timely::int) AS pct FROM post GROUP BY band ORDER BY band;
-- 06 Contribution per order · INR
SELECT band,sum(cm)/sum(qty) AS margin FROM ledger GROUP BY band ORDER BY band;
-- 07 Lowest night margin · INR per order
SELECT city,sum(cm)/sum(qty) AS margin FROM ledger WHERE band='Night'
GROUP BY city ORDER BY margin LIMIT 1;
-- 08 Repeat among night buyers · %
SELECT 100*avg((n>=2)::int) AS pct FROM
(SELECT customer_id,count(*) n FROM post WHERE band='Night' GROUP BY customer_id);
-- 09 Refunded share of GMV · %
SELECT band,100*sum(refund)/sum(gmv) AS pct FROM post GROUP BY band ORDER BY band;
-- 10 Duplicate events removed
SELECT count(*)-count(DISTINCT order_id) AS duplicates FROM src;
-- 11 Raw UTC records
SELECT count(*) AS utc_rows FROM src WHERE ends_with(created_at,'Z');
-- 12 Night orders per assignee and relative lift · %
WITH rates AS (
 SELECT experiment_group,count(p.order_id)*1.0/count(DISTINCT u.customer_id) AS rate
 FROM users u LEFT JOIN post p ON u.customer_id=p.customer_id AND p.band='Night'
 GROUP BY experiment_group)
SELECT max(rate) FILTER(WHERE experiment_group='free_delivery') AS waived,
 max(rate) FILTER(WHERE experiment_group='control') AS paid,
 100*(waived/paid-1) AS lift FROM rates;
