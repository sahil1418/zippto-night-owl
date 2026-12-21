# Zippto Night Owl • Fee experiment and city economics

**Restore the ₹25 night fee.** Keep Bengaluru, test Mumbai and reduce low-density shifts only where costs are avoidable. Night orders lost ₹21.52 each. The waiver lifted orders per assignee by 14.85% but reduced variable night contribution by ₹12.48 per assignee.

[Read the report](Night-Owl.pdf) · [One-page CFO memo](CFO-Memo.pdf) · [12 answers and SQL](ANSWERS.md) · [Walkthrough](WALKTHROUGH.md)

## Dashboard

Use Python 3.12. The bundled aggregate cube runs without raw data or external API keys.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On Streamlit Community Cloud deploy the main branch with app.py at repository root, Python 3.12 and public visibility. Share the resulting URL and the GitHub link to Night-Owl.pdf. Test both signed out before submitting.

The default view shows all eight launch weeks at night. Select city, hour band, Monday and assignment. Choose a breakdown to compare stores, hours or dates. Repeat is recomputed within each selection. The chat supports named metrics and breakdowns under sidebar filters. It does not generate arbitrary SQL. The experiment tab always uses all assignees.

## Rebuild and verify

```sh
python build.py
python cube.py
python test_app.py
```

build.py downloads the [original v1.1 ZIP](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) and verifies its SHA-256 on download. Alternatively extract the supplied archive to raw/ first. The SQL runs in memory. model.sql normalizes timestamps before applying DISTINCT and asserts uniqueness through build.py. answers.sql contains the twelve queries. cube.py rebuilds views.csv.gz and may take several minutes. The public repository contains only aggregate outputs and code.

To typeset the PDFs on Linux with DejaVu fonts present, install reportlab and pypdf then run python report.py. The written interpretation is specific to the v1.1 snapshot. Check narrative and regression constants before using another release.

## Supporting tables

- [Audit](audit.csv), [city × band](economics.csv), [city × hour](hourly.csv), [store](store.csv), [weekly](weekly.csv)
- [Experiment](experiment.csv), [daytime comparison](daytime.csv), [paid scenario](paid_scenario.csv), [forecast](forecast.csv)

In experiment.csv, buy and repeat are 1+ and 2+ night orders per assignee as proportions. n and d are night and day counts per user. g is gross basket value, v is night contribution before shifts, alloc deducts allocated shifts and total combines v with daytime contribution. W1–W8 and lift express relative differences as fractions. Other effects are free minus paid. late-early uses the within-person change in weekly orders. Confidence limits and two-sided p values are pointwise. The all-day outcome is exploratory. An extremely small p may round to zero numerically.
