"""PDFs match the computed numbers, links point at real files, and nothing private is committed."""
import csv
import gzip
import re
import subprocess

import pandas as pd
import pytest
from conftest import ROOT
from pypdf import PdfReader

from dashboard.data import metrics
from nightowl.formatting import count, inr, money, pct

M = metrics()
PUBLIC = ["README.md", "ANSWERS.md", "WALKTHROUGH.md", "CHANGELOG.md", *[f"docs/{p.name}" for p in (ROOT / "docs").glob("*.md")]]


def read(name):
    r = PdfReader(ROOT / name)
    t = " ".join(p.extract_text() for p in r.pages).replace("\u00a0", " ")
    return r, re.sub(r"\s+", " ", t)


def tracked():
    try:
        out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    return [f for f in out.splitlines() if (ROOT / f).is_file()]


def test_memo_is_one_page_with_the_computed_numbers():
    r, t = read("CFO-Memo.pdf")
    assert len(r.pages) == 1
    for v in [money(-M["night_total"]), money(M["plan_total"]), money(M["plan_stress"]), money(-M["waiver_total"]), pct(M["lift"], 1), inr(M["night_unit"]), money(M["paid_Bengaluru"]), money(M["plan_Hyderabad"]), count(M["fc_total"]), inr(-M["both_strict"])]:
        assert v in t, v


def test_report_has_every_section_and_the_computed_numbers():
    r, t = read("Night-Owl.pdf")
    assert "End free night delivery" in r.pages[0].extract_text() and "Three pieces of evidence" in r.pages[0].extract_text()      # the CFO memo
    assert "1. Executive decision" in r.pages[1].extract_text()
    assert 8 <= len(r.pages) <= 16 and all(len(p.extract_text()) > 400 for p in r.pages)
    for h in ["Executive decision", "Business problem", "Data quality audit", "Core business metrics", "Unit economics", "City and store profitability", "Experiment", "Novelty or habit", "replace day orders", "Four-week forecast", "Scenarios", "Recommendations and roadmap", "AI judgment and limitations", "Appendix"]:
        assert h in t, h
    for v in [inr(M["night_cm"]), inr(M["day_cm"]), pct(M["repeat"]), pct(M["lift"], 1), count(M["delivered"]), inr(M["paid_unit"]), money(M["closed_two_total"]), money(M["fc_paid_result"]), pct(M["displaced_worst"], 1), "0.746706", "0.650129"]:
        assert v in t, v


def test_submission_report_follows_the_checklist():
    """Memo on exactly one page, all twelve questions, and each query as it stands in the repository."""
    import csv as c
    r, t = read("Night-Owl-Submission.pdf")
    one, two = r.pages[0].extract_text(), r.pages[1].extract_text()
    assert "Three pieces of evidence" in one and "What would change this advice" in one and "Next steps" not in two and "twelve business questions" in two
    sql = (ROOT / "sql" / "answers.sql").read_text(encoding="utf-8")
    flat, squash = re.sub(r"\s+", "", t), lambda s: re.sub(r"\s+", "", s)
    for a in c.DictReader(open(ROOT / "outputs" / "answers.csv", encoding="utf-8")):
        assert f"Q{a['number']}" in t and squash(a["question"]) in flat, a["number"]
        assert all(flat.count(squash(p)) >= 2 for p in a["answer"].split("; ")), a["number"]        # in the table and beside its query
        assert squash(a["sql"]) in flat and squash(a["sql"]) in squash(sql), a["number"]


def test_submission_report_covers_every_mandatory_item():
    """M1 to M7 and the bonus items of the brief, all in the one document that is submitted."""
    t = re.sub(r"\s+", " ", read("Night-Owl-Submission.pdf")[1])
    b, q = pd.read_csv(ROOT / "outputs" / "econ_city_band.csv"), pd.read_csv(ROOT / "outputs" / "dq_audit.csv").set_index("issue")
    need = dict(
        M1=["Every issue found", "Before → after", *[count(int(q.rows_affected[i])).replace("1,02,", "102,") for i in ("Mixed UTC and IST timestamps", "City spelling variants", "Duplicates, hidden by format", "Test orders", "Cancelled orders", "Refund rows")]],
        M2=["Are night orders margin-positive? No.", "From GMV to margin", "Net revenue", *[inr(v) for v in b.cm_per_order]],
        M4=["Was the split random?", "Placed a night order", "Night orders per buyer", "Night average order value", "Night contribution per order", "95% interval", "by week", "Could this result be wrong?"],
        M6=["Decision.", "Three pieces of evidence", "Risks"],
        M7=["Where AI helped.", "How it was checked.", "Where it was wrong.", "A mistake the AI made"],
        bonus=["Do night users order more during the day too?", "Daily night orders and forecast", "Ask the data."])
    assert not {k: miss for k, v in need.items() if (miss := [x for x in v if x not in t])}


@pytest.mark.raw
def test_queries_run_on_raw_data_give_the_numbers_in_both_reports(db):
    from nightowl import warehouse
    res = {k: d for k, _, _, d in warehouse.answers(db)}
    shown = [f"{int(res[1].iloc[0, 0]):,}", *[f"{x.city} ₹{x.net_gmv:,.2f}" for x in res[2].itertuples()], f"{res[3].iloc[0, 0]:.2f}%", f"{res[8].iloc[0, 0]:.2f}%", f"{int(res[10].iloc[0, 0]):,}", f"{int(res[11].iloc[0, 0]):,}",
             f"{res[12].free_delivery[0]:.6f}", f"{res[12].control[0]:.6f}", f"{res[12].lift_pct[0]:.2f}%", f"Hyderabad −₹{-res[7].iloc[0, 1]:.2f}"]
    for k, f in ((4, "{} ₹{:.2f}"), (5, "{} {:.2f}%"), (9, "{} {:.2f}%")):
        shown += [f.format(*x) for x in res[k].itertuples(index=False)]
    shown += [inr(float(v)) for v in res[6].iloc[:, 1]]
    assert len(shown) == 21
    for name in ("Night-Owl-Submission.pdf", "Night-Owl.pdf"):
        t = read(name)[1]
        assert not [s for s in shown if s not in t], name


def test_public_links_kept():
    for f in ["Night-Owl-Submission.pdf", "Night-Owl.pdf", "CFO-Memo.pdf", "ANSWERS.md", "app.py", "requirements.txt", "README.md"]:
        assert (ROOT / f).is_file(), f


@pytest.mark.parametrize("name", PUBLIC)
def test_relative_links_resolve(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    for link in re.findall(r"\]\((?!https?:|#|mailto:)([^)#]+)", text) + re.findall(r'(?:src|href)="(?!https?:|#)([^"]+)"', text):
        assert ((ROOT / name).parent / link).exists(), f"{name} -> {link}"


def test_no_raw_rows_or_secrets_are_published():
    ids = re.compile(rb"\b(C\d{6}|O\d{7})\b")
    secret = re.compile(rb"(sk-[A-Za-z0-9_-]{20,}|gsk_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_\w{30,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY)")
    for f in tracked():
        assert not re.search(r"(^|/)(data|raw)/|secrets\.toml$|\.env$|(^|/)(customers|orders)\.csv$|\.parquet$|\.duckdb$", f), f
        b = (ROOT / f).read_bytes()
        b = gzip.decompress(b) if f.endswith(".gz") else b
        assert not ids.search(b), f"customer or order id in {f}"
        assert not secret.search(b), f"secret in {f}"


def test_published_tables_have_no_customer_columns():
    for p in (ROOT / "outputs").glob("*.csv*"):
        with (gzip.open if p.suffix == ".gz" else open)(p, "rt", encoding="utf-8") as f:
            assert not {"customer_id", "order_id", "rider_id"} & set(next(csv.reader(f))), p.name
