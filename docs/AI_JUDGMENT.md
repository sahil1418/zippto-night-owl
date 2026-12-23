# AI judgment

## Who did what

| Work | Who |
|---|---|
| Brief, scope, rules (no paid service, no invented numbers, no raw data in the repository) and the decision to submit | Sahil Kumar |
| SQL, Python, tests, charts, PDF layout, first drafts of all text | Claude, Anthropic's coding assistant |
| Audit of the first version and the corrections below | Claude, working from Sahil's instructions |
| Understanding, defending and owning the result | Sahil Kumar |

The dashboard's assistant does **not** show AI-generated answers. Fixed rules match a question to a calculation. Only when the rules cannot read a question may an AI model (`openai/gpt-oss-20b`, or the larger `openai/gpt-oss-120b` when that is busy, through OpenRouter or Groq) reword it, and the rules then calculate the answer. The page shows the new wording, so a misreading is visible. A reworded question that adds or drops a city, or adds a number, is thrown away. A model that wrote the answers itself would sound more fluent but could state a wrong number with confidence, which is the wrong trade for a CFO.

## Where AI helped

- Writing the same calculation twice, in SQL and in pandas, so that one could check the other.
- Running many variations quickly: nine cleaning mistakes, five estimation methods, ten forecasts, 11,340 filter combinations.
- Attacking its own first version, which is how most of the errors below were found.

## Mistakes it made

| # | Mistake | How it was detected | Correction |
|---|---|---|---|
| 1 | **900 "missing" customers.** An integrity check said 900 orders had no customer record, which looked like lost data. | The rows were read, not just counted. All 900 had `is_test = true`. | Test orders are removed before the check. A test now asserts this. |
| 2 | **Fade overstated.** The first memo said the offer's lift fell "to roughly zero", leaning on week 8 alone. | Pooling weeks 5 to 8 gave +7.5% (95% CI 2.3% to 12.7%). One week can only detect about 11%. | The claim is limited to weeks 7 and 8 together, with an interval. |
| 3 | **Missing context on on-time rates.** The first version listed 80% at night and 67% by day without saying that the promises differ, so night looked faster. | The `promised_minutes` column: 15 at night, 10 by day. | Both are also shown on a 10-minute basis: 28.4% against 66.6%. |
| 4 | **Refund story backwards.** The audit first assumed that refunds booked six hours late would hide night refunds. | The calculation was run that way. The night rate rose from 2.72% to 3.71%, because evening orders' refunds land after midnight. | The explanation was reversed. |
| 5 | **Forecast chosen before testing.** A 14-day average was picked by judgement, with a range that was too narrow. | The back-test preferred 7 days, and actual results fell outside the range too often. | Method and ranges now come from the back-test. |
| 6 | **Overclaimed headline.** "Stores are half empty" implied a capacity limit that the data does not contain. | Reading the claim against the evidence: only break-even is known. | It now says too few orders share each store's cost. |
| 7 | **Hidden character in the PDFs.** An invisible symbol stopped amounts breaking across lines, but broke copied text. | An automated test could not find "−₹21.52" in the PDF text. | Replaced with a normal layout rule. |
| 8 | **Unfair audit.** The first draft of [AUDIT.md](AUDIT.md) said the original memo was not one page and that closure savings were taken for granted. Both were false. | The draft was checked line by line against the original PDFs. | False findings removed, others softened, and the good parts of version 1 credited. |
| 9 | **Unknown city ignored.** The assistant answered "how much did we make in Nagpur" with the total for all cities, because only some city names were on its refusal list. | Trying loosely worded and trap questions before adding the AI reader. | Longer list, plus a rule that declines any unfamiliar place name. |

## How to check it

`python -m pytest -n auto` runs every check. `outputs/reconciliation.csv` shows SQL and pandas agreeing. [DATA_QUALITY.md](DATA_QUALITY.md) shows the effect of each cleaning rule.

## What AI could not settle

- Whether ₹2,300 a night is truly avoidable when a store closes.
- Whether two stores can cover a city's distances. The data has no locations.
- How much loss is acceptable while testing.
- The 10% of orders assumed lost after closures. It is an assumption, so the break-even loss (11% in Gurugram, 15% in Hyderabad) is always shown beside it.
