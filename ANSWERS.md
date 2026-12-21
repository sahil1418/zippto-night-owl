# Zippto • v1.1

Night is [00:00, 04:00) IST. Launch was 28 Sep 2026. Q12 gives waived, paid, lift in that order.

| Question | Result | Executable SQL after model.sql |
|---|---|---|
| 01 Delivered orders · all weeks | 316981 | `SELECT count(*) AS delivered FROM orders;` |
| 02 Net GMV by city · INR | Bengaluru · 32,123,771.74<br>Mumbai · 29,164,027.49<br>Gurugram · 17,017,372.66<br>Hyderabad · 16,815,852.52 | `SELECT city,sum(net_gmv) AS net_inr FROM post GROUP BY city ORDER BY net_inr DESC;` |
| 03 Night share · % | 16.89 | `SELECT 100*avg((band='Night')::int) AS pct FROM post;` |
| 04 Average basket · INR | Day · 575.30<br>Night · 475.08 | `SELECT band,avg(gmv) AS aov FROM post GROUP BY band ORDER BY band;` |
| 05 On time · % | Day · 66.58<br>Night · 80.31 | `SELECT band,100*avg(timely::int) AS pct FROM post GROUP BY band ORDER BY band;` |
| 06 Contribution per order · INR | Day · 97.17<br>Night · -21.52 | `SELECT band,sum(cm)/sum(qty) AS margin FROM ledger GROUP BY band ORDER BY band;` |
| 07 Lowest night margin · INR per order | Hyderabad · -52.14 | `SELECT city,sum(cm)/sum(qty) AS margin FROM ledger WHERE band='Night' GROUP BY city ORDER BY margin LIMIT 1;` |
| 08 Repeat among night buyers · % | 85.72 | `SELECT 100*avg((n>=2)::int) AS pct FROM (SELECT customer_id,count(*) n FROM post WHERE band='Night' GROUP BY customer_id);` |
| 09 Refunded share of GMV · % | Day · 1.81<br>Night · 2.72 | `SELECT band,100*sum(refund)/sum(gmv) AS pct FROM post GROUP BY band ORDER BY band;` |
| 10 Duplicate events removed | 3702 | `SELECT count(*)-count(DISTINCT order_id) AS duplicates FROM src;` |
| 11 Raw UTC records | 102224 | `SELECT count(*) AS utc_rows FROM src WHERE ends_with(created_at,'Z');` |
| 12 Night orders per assignee and relative lift · % | 0.746706 · 0.650129 · 14.854998 | `WITH rates AS ( SELECT experiment_group,count(p.order_id)*1.0/count(DISTINCT u.customer_id) AS rate FROM users u LEFT JOIN post p ON u.customer_id=p.customer_id AND p.band='Night' GROUP BY experiment_group) SELECT max(rate) FILTER(WHERE experiment_group='free_delivery') AS waived, max(rate) FILTER(WHERE experiment_group='control') AS paid, 100*(waived/paid-1) AS lift FROM rates;` |
