import streamlit as st

from ..data import ROOT, metrics, table
from ..language import METRICS
from ..ui import frame, header, note
from nightowl.formatting import count, inr, num, pct

REPO = "https://github.com/sahil1418/zippto-night-owl/blob/main/"


def page():
    M = metrics()
    header("How the numbers were made, and how they were checked",
           f"{count(M['raw_rows'])} raw rows became {count(M['delivered'])} delivered orders. The biggest risk was time zones: reading UTC rows as IST would have moved night contribution from {inr(M['night_cm'])} to {inr(M['dq_cm_utc'])} per order.")
    st.header("Cleaning steps")
    left, right = st.columns(2, gap="large")
    with left:
        f = table("dq_funnel").copy()
        f.columns = ["Step", "Rows left", "Removed"]
        frame(f, **{"Rows left": "0", "Removed": "0"})
        note("Order matters. Times and city names are normalised before duplicates are removed, because 2,569 of the 3,702 duplicates differ only in those fields.")
    with right:
        st.markdown(f"""**What was hidden in the raw file**
- {count(M['utc_rows'])} timestamps in UTC, mixed with IST. {count(M['utc_flips'])} of them land in the wrong day or night band if read as IST.
- 13 spellings of four city names.
- 1,133 exact duplicate rows, and 2,569 more disguised by those two problems.
- Refunds booked six hours after the order, so evening orders' refunds look like night refunds.""")
    st.subheader("What each mistake would have cost")
    c = table("dq_counterfactual")[["scenario", "delivered_16w", "night_share_pct", "night_cm_per_order", "night_refund_pct", "lift_pct"]].copy()
    c.columns = ["If this rule were skipped", "Delivered orders", "Night share", "Night margin", "Night refunds", "Experiment lift"]
    frame(c, **{"Delivered orders": "0", "Night share": "%2", "Night margin": "₹2", "Night refunds": "%2", "Experiment lift": "%2"})
    st.header("Issue log")
    a = table("dq_audit").copy()
    a.columns = ["Issue", "How it was detected", "Rows affected", "Rows before", "Rows after", "Resolution", "Business impact"]
    a["Rows affected"] = a["Rows affected"].map(count)
    for k in ("Rows before", "Rows after"):
        a[k] = [count(int(v)) if str(v).isdigit() else v for v in a[k]]
    st.dataframe(a[["Issue", "Rows affected", "Resolution", "Business impact", "How it was detected", "Rows before", "Rows after"]], hide_index=True, width="stretch", height=35 * (len(a) + 1) + 3)
    st.header("Reconciliation")
    r = table("reconciliation").copy()
    r["pass"] = r["pass"].map({True: "Pass", False: "FAIL"})
    r[["value", "expected"]] = r[["value", "expected"]].map(lambda v: count(v) if float(v).is_integer() else num(v))
    r.columns = ["Check", "Value", "Expected", "Result"]
    frame(r, height=35 * (len(r) + 1) + 3)
    note("The build stops if any of these fail. The SQL model and a separate pandas version must agree before anything is written.")
    st.header("Twelve official answers")
    q = table("answers")
    for x in q.itertuples():
        with st.expander(f"{x.number}. {x.question}"):
            st.markdown(f"**{x.answer}**  \n{x.method}")
            st.code(x.sql, language="sql")
    st.header("Definitions and assumptions")
    st.markdown("\n".join(f"- **{m.label}:** {m.formula}" for m in METRICS))
    st.markdown(f"""- **Night** is 00:00 to 03:59 IST. **Launch** is 28 September 2026, 00:00 IST.
- **Store cost** is ₹2,300 for each of 16 stores on each of 56 nights ({count(896)} store-nights), split over that store-night's orders. Stores with no orders would still be charged; the quietest store-night had 10.
- **On-time** compares unlike promises: 15 minutes at night, 10 by day. On a common 10-minute promise night is {pct(M['night_within_10'], 1)} and day {pct(M['day_on_time'], 1)}.
- **Refunds** reduce net GMV but not contribution, because the cost sheet does not mention them. Unit economics shows the stricter view.""")
    st.header("Files")
    st.markdown(f"[Model SQL]({REPO}sql/model.sql) · [Answer SQL]({REPO}sql/answers.sql) · [Twelve answers]({REPO}ANSWERS.md) · [Report]({REPO}Night-Owl.pdf) · [CFO memo]({REPO}CFO-Memo.pdf) · [Audit]({REPO}docs/AUDIT.md)")
    name = st.selectbox("Download an output table", sorted(p.name for p in (ROOT / "outputs").glob("*") if p.is_file()))
    st.download_button("Download", (ROOT / "outputs" / name).read_bytes(), name)
