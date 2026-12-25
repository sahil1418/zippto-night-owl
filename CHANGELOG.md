# Changelog

## 2.3 · 25 December 2026

- `Night-Owl-Submission.pdf` now covers every mandatory item in the brief by itself: the full data-issue table with counts before and after, the build-up from GMV to margin, margin by city and hour band, randomisation checks, frequency, AOV and margin effects, a direct answer on daytime ordering, and AI judgment. A test checks that none goes missing.

## 2.2 · 24 December 2026

- **Combined risk table:** the recommended plan when stores lose 0 to 20% of orders and only 70 to 100% of their cost stops. It beats keeping four stores in all 20 cases but makes a profit in 11. Shown in `Night-Owl-Submission.pdf` and on the dashboard's Forecast & scenarios page.
- **First-time visitor test,** done by Claude, not yet by an outside user. It led to four fixes: Ask the data now explains why a city loses money; the Overview gives the reason beside the 84% figure; "CM per order" is now "Contribution per order"; the sidebar offers the submission report.

## 2.1 · 24 December 2026

- **Ask the data** can use an optional AI model to reword questions its rules cannot read. The rules still calculate every answer. It needs a key in Streamlit secrets and works as before without one.
- **Fixed:** a question about a city outside the data, such as Nagpur, returned the total for all cities. It is now declined.
- `Night-Owl.pdf` opens with the one-page CFO memo again, so one link holds both. `CFO-Memo.pdf` is still available on its own.
- **New:** `Night-Owl-Submission.pdf`, a shorter report with the CFO memo on page 1 and each of the twelve questions beside its query. A test runs every query on the raw data and compares it with both reports.
- Limits on calls, a memory of repeated questions, and tests for bad replies, outages and key safety.

## 2.0 · 22 December 2026

The twelve submitted answers are unchanged. Their explanation, evidence and presentation are not.

### Corrected
- The memo said the offer's lift fell "to roughly zero". That was week 8 alone. Weeks 5 to 8 still average +7.5%; only weeks 7 and 8 together cannot be told apart from zero.
- On-time rates now say that the promises differ: 15 minutes at night, 10 by day.

### Added
- **Decision:** a costed plan (₹25 for all, two stores each in Gurugram and Hyderabad), its break-even points and a rule for stopping.
- **Economics:** full bridge from basket to contribution, break-even for every city by five levers, customers needed per store, stricter accounting views, avoidable cost, late-hour closing.
- **Experiment:** balance checks, 14 outcomes with intervals and corrected p-values, five estimation methods, city effects, detectable effect sizes, limits and follow-up designs.
- **Habit:** no-habit model, reorder odds by order number, cohorts, time to second order.
- **Daytime:** seven comparisons, including a before-launch placebo.
- **Forecast:** ten methods back-tested, 80% and 95% ranges, city level, and the result without the offer.
- **Dashboard:** seven pages, store and hour drill-down, scenario simulator, downloads, phone layout.
- **Ask the data:** follow-ups, comparisons, scenarios, sources, and refusals instead of guesses.
- **Data quality:** 25 checks, the cost of each mistake, and 13 reconciliations that stop the build.
- **Tests:** the SQL model by hand, raw-data recalculation, 11,340 filter combinations, all pages, both PDFs, privacy scan. Automated run on GitHub.

### Changed
- `model.sql` and `answers.sql` moved to `sql/`; analysis code to `src/nightowl/`; tables to `outputs/`.
- The report and the one-page memo were rewritten.
- `Night-Owl.pdf`, `CFO-Memo.pdf`, `ANSWERS.md` and `app.py` keep their old locations, so existing links work.

## 1.0

First submission: twelve answers, report, memo and dashboard.
