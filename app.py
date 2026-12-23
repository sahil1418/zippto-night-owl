"""Zippto Night Owl dashboard. Run with: streamlit run app.py"""
import streamlit as st

from dashboard.data import ARM_LABEL, CITIES, ROOT, WEEK_LABEL, Selection, store_city
from dashboard.ui import CSS
from dashboard.views import ask, customers, economics, experiment, method, outlook, overview
from nightowl.config import BANDS

st.set_page_config(page_title="Zippto Night Owl", page_icon=":material/nights_stay:", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

current = st.navigation([
    st.Page(overview.page, title="Overview", url_path="overview", default=True),
    st.Page(economics.page, title="Unit economics", url_path="economics"),
    st.Page(experiment.page, title="Experiment", url_path="experiment"),
    st.Page(customers.page, title="Customers", url_path="customers"),
    st.Page(outlook.page, title="Forecast & scenarios", url_path="outlook"),
    st.Page(ask.page, title="Ask the data", url_path="ask"),
    st.Page(method.page, title="Data & method", url_path="method"),
], position="top")

ALL = "All stores"


def reset():
    st.session_state.update(f_city=[], f_band="Night 00-04", f_weeks=(1, 8), f_arm="Both", f_store=ALL)


with st.sidebar:
    st.header("Filters")
    city = st.multiselect("City", CITIES, placeholder="All cities", key="f_city")
    band = st.selectbox("Hour band", list(BANDS), index=1, key="f_band", help="IST. No orders exist from 04:00 to 05:59.")
    weeks = st.select_slider("Weeks since launch", list(WEEK_LABEL), value=(1, 8), format_func=WEEK_LABEL.get, key="f_weeks")
    arm = st.radio("Experiment group", ["Both", *ARM_LABEL.values()], key="f_arm")
    options = [ALL] + [s for s, c in store_city().items() if not city or c in city]
    if st.session_state.get("f_store", ALL) not in options:
        st.session_state["f_store"] = ALL
    store = st.selectbox("Store", options, key="f_store")
    st.button("Reset filters", on_click=reset, width="stretch")
    st.caption("Filters drive Overview and Unit economics. Pages built on the experiment say so and keep the full population.")
    st.divider()
    for label, name in [("Report (PDF)", "Night-Owl-Submission.pdf"), ("Full analysis (PDF)", "Night-Owl.pdf"), ("CFO memo (PDF)", "CFO-Memo.pdf")]:
        if (ROOT / name).exists():
            st.download_button(label, (ROOT / name).read_bytes(), name, "application/pdf", width="stretch")
    st.markdown("[Source on GitHub](https://github.com/sahil1418/zippto-night-owl)")

st.session_state["selection"] = Selection(
    cities=() if store != ALL or len(city) == len(CITIES) else tuple(city), band=band, weeks=tuple(weeks),
    arms=tuple(k for k, v in ARM_LABEL.items() if v == arm), store="" if store == ALL else store)
current.run()
