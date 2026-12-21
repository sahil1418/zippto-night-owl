"""One row per ASSIGNED customer, including those who never ordered."""

SQL_USERS = """
WITH pre AS (
  SELECT customer_id, count(*) pre_orders, sum(gmv) pre_gmv, sum(refund) pre_refund, sum(variable_cm) pre_cm
  FROM orders WHERE ist < TIMESTAMP '2026-09-28' GROUP BY 1
), night AS (
  SELECT customer_id, sum(qty) n, sum(gmv) n_gmv, sum(refund) n_refund, sum(on_time) n_ontime, sum(discount) n_disc,
         sum(variable_cm) n_cm, sum(cm) n_alloc, min(dt) first_night, count(DISTINCT store_id) n_stores
  FROM ledger WHERE band = 'Night' AND qty = 1 GROUP BY 1
), day AS (
  SELECT customer_id, sum(qty) d, sum(gmv) d_gmv, sum(refund) d_refund, sum(variable_cm) d_cm
  FROM ledger WHERE band = 'Day' GROUP BY 1
), weekly AS (
  SELECT customer_id, """ + ", ".join(
    f"count(*) FILTER (WHERE wk = DATE '2026-09-28' + {7 * i}) w{i + 1}" for i in range(8)) + """
  FROM post WHERE band = 'Night' GROUP BY 1
)
SELECT u.customer_id, u.city, u.experiment_group arm, (u.experiment_group = 'free_delivery')::INT t,
       date_diff('day', u.signup_date, DATE '2026-09-28') tenure, first_night,
       COLUMNS(lambda c: c SIMILAR TO 'pre_.*|n|n_.*|d|d_.*|w[1-8]')
FROM users u LEFT JOIN pre USING (customer_id) LEFT JOIN night USING (customer_id)
LEFT JOIN day USING (customer_id) LEFT JOIN weekly USING (customer_id)
ORDER BY customer_id
"""


def user_frame(db):
    x = db.sql(SQL_USERS).df()
    num = [c for c in x.columns if c not in ("customer_id", "city", "arm", "first_night")]
    x[num] = x[num].astype(float).fillna(0.0)
    x["buy"] = (x.n > 0).astype(float)
    x["two"] = (x.n >= 2).astype(float)
    x["one"] = 1.0
    x["total_cm"] = x.n_cm + x.d_cm
    x["change"] = x.d - x.pre_orders
    x["early"] = x[["w1", "w2", "w3", "w4"]].sum(axis=1)
    x["late"] = x[["w5", "w6", "w7", "w8"]].sum(axis=1)
    return x
