# Zippto Night Owl

**Should Zippto expand night delivery? Not yet.** Charge ₹25 on every night order, run two night stores instead of four in Gurugram and in Hyderabad, and open no new city until the current ones cover their stores.

| [**Open the live dashboard**](https://zippto-night-owl-sahil1418.streamlit.app/) | [**Read the report**: CFO memo and the 12 questions (PDF)](Night-Owl-Submission.pdf) | [**Full analysis** (PDF)](Night-Owl.pdf) | [**One-page CFO memo** (PDF)](CFO-Memo.pdf) | [**12 answers with SQL**](ANSWERS.md) |
|---|---|---|---|---|

![Dashboard overview: recommendation, key figures and city results](assets/overview.png)

## The problem

Zippto opened night delivery (00:00 to 04:00) at 16 stores in four cities on 28 September 2026. Half of its 42,000 customers were randomly given free night delivery; the rest paid ₹25. Growth wants to expand because most night buyers come back. The CFO thinks every order loses money. This project cleans the raw orders, works out who is right, and recommends what to do.

## What the data says

| Finding | Evidence |
|---|---|
| **Night loses money because of store cost, not the orders** | An order earns ₹48.71 after rider and packaging, then carries ₹70.23 of store cost. A store needs 47 orders a night and gets 33. Total: −₹6.32 lakh in eight weeks |
| **Two cities cause 84% of the loss** | Customers order at the same rate everywhere, but Gurugram and Hyderabad have half as many customers per store. A night store needs about 3,200 |
| **Free delivery cost more than it brought** | Orders per customer rose 14.9% (95% CI 10.0% to 19.7%). It needed 66% to pay for itself. Cost: ₹2.63 lakh |
| **The 86% repeat rate is not a habit** | Steady customers ordering at random would repeat 83.1% of the time; paying customers actually repeat 83.3%. The offer's lift faded from 37% to 3.7% |
| **Night orders do not replace day orders** | Seven comparisons, none showing clear displacement |
| **The plan is modelled at about +₹87,868 per eight weeks** | Assumes the two cities lose 10% of their orders. It falls to +₹28,566 at 20%, and needs at least 83% of the closed stores' cost to stop. If both go wrong it can still lose money, but it beats keeping all 16 stores in every case tested |

The experiment result is firm. The store plan is a judgement, because no store was closed in the data. The report says so and sets a rule for stopping.

## Dashboard

Seven pages: overview, unit economics, experiment, customers, forecast and scenarios, ask the data, and data and method. Filter by city, hour band, week, experiment group and store.

| Experiment | Forecast and scenario simulator |
|---|---|
| ![Experiment page: weekly lift and effect on each outcome](assets/experiment.png) | ![Forecast page: four-week forecast with ranges](assets/outlook.png) |

**Ask the data** answers questions in plain English and handles follow-ups. Each question is matched to a fixed calculation on published totals, and it declines anything it cannot calculate. If the rules cannot read a question or are unsure of it, an optional AI model may reword it; the rules still calculate the answer, so **no number ever comes from AI**. Without an API key it works on rules alone.

![Ask the data: a fee question answered with a caution about untested fees](assets/ask.png)

## How it works

```mermaid
flowchart LR
  A[Raw files<br/>checksum verified] --> B[sql/model.sql<br/>clean, de-duplicate, ledger]
  A --> C[quality.py<br/>separate pandas version]
  B --> D{Do they agree?}
  C --> D
  D -->|yes| E[Analysis<br/>experiment, habit, economics, forecast]
  D -->|no| X[Build stops]
  E --> F[outputs/<br/>totals only, no customer rows]
  F --> G[Dashboard]
  F --> H[Report and memo]
  F --> I[Ask the data]
```

- **Cleaning.** Times are converted to IST and city names taken from the store **before** duplicates are removed. Otherwise 2,569 of 3,702 duplicates would survive. Full log: [docs/DATA_QUALITY.md](docs/DATA_QUALITY.md).
- **Contribution** = 22% × (GMV − discount) + delivery fee − rider − ₹7 packaging − store cost. The ₹2,300 is charged for all 896 store-nights (16 stores × 56 nights) and shared across that night's orders.
- **Experiment.** Everyone assigned is compared, including people who never ordered. Welch intervals, a user bootstrap, regression adjustment and corrections for multiple tests.
- **Forecast.** Ten methods compared on data they had not seen; the simplest one won.

## Project structure

```text
app.py                 dashboard entry point
dashboard/             pages, charts, filters, assistant
sql/                   model.sql (cleaning and ledger), answers.sql (the 12 queries)
src/nightowl/          analysis: quality, experiment, habit, economics, daytime, forecast, scenarios
outputs/               every published number, as CSV and metrics.json
reports/               source of the two PDFs
tests/                 automated checks
docs/                  audit, data quality log, AI judgment
```

## Run it

Python 3.12. The dashboard needs only the files in this repository.

```sh
pip install -r requirements.txt
streamlit run app.py
```

**Optional AI reader.** Create `.streamlit/secrets.toml` (ignored by Git) with an OpenRouter or Groq key. On Streamlit Community Cloud, add the same line under Settings → Secrets.

```toml
AI_API_KEY = "your-key"
```

Calls are limited to 20 per visitor and 300 a day, and a repeated question is not sent twice. Questions the rules clearly understand are never sent.

To rebuild every number, install the pipeline packages. The first run downloads the original data (checksum verified) into `data/`, which is never committed.

```sh
pip install -r requirements-pipeline.txt
PYTHONPATH=src python -m nightowl.pipeline     # PowerShell: $env:PYTHONPATH="src"; python -m nightowl.pipeline
python reports/build.py                        # needs Chrome, Edge or: playwright install chromium
python -m pytest -n auto
```

The pipeline takes about a minute and gives identical files each time. The full test run takes about three minutes on a laptop.

## Tests

- The SQL model is run on a tiny made-up dataset where each answer can be checked by hand, including midnight UTC and stores with no orders.
- The 12 answers are recalculated from raw data in both SQL and pandas.
- **All 11,340 combinations** of city, hour band, week range and group are compared with the raw orders.
- The assistant is checked for right answers, refusals, follow-ups and strange input, and its AI reader for bad replies, outages, spending limits and key safety.
- Each dashboard page is loaded and its controls moved. The PDFs are checked against the same numbers.
- The repository is scanned for customer ids, raw files and keys.

## Assumptions and limits

- Eight weeks of night data. No season, festival or competitor information.
- The cost sheet does not mention refunds. If refunds are written off and discounts are fully Zippto-funded, the night loss is ₹42.89 per order instead of ₹21.52.
- Savings from closing a store assume its ₹2,300 really stops. Finance must confirm.
- Only ₹0 and ₹25 were tested. Results above ₹25 are extrapolation and labelled as such.
- Every customer could order at night, so the experiment measures the fee, not the value of opening at night.

## Use of AI

Claude, Anthropic's coding assistant, wrote most of the code and first drafts, and carried out the audit behind this version, under my direction. [docs/AI_JUDGMENT.md](docs/AI_JUDGMENT.md) lists what was delegated, how it was checked, and the mistakes it made.

More: [interview walkthrough](WALKTHROUGH.md) · [audit of version 1](docs/AUDIT.md) · [changelog](CHANGELOG.md)

Sahil Kumar, IIIT Allahabad. The bundled font, Source Sans, is by Adobe under the [SIL Open Font License](https://openfontlicense.org/).
