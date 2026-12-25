# Audit of the first version, and what changed

The first version was checked as an outside reviewer would check it: rebuild every number separately, attack each claim, then use the dashboard on a laptop and a phone.

**All twelve numerical answers were right** and are unchanged. The first version also had several things worth keeping: every assigned customer stayed in the experiment, all 896 store-nights were charged, and its memo already warned that savings from closing stores must be verified. No critical error was found.

The gaps were in how some numbers were described, how much evidence stood behind the store recommendation, and how hard the work was to read.

## Findings

| Level | Finding in the first version | Why it matters | What was done |
|---|---|---|---|
| Critical | None | All twelve answers and the main experiment estimates were reproduced | - |
| High | The memo said the offer's lift fell "to roughly zero" | That is week 8 alone. Weeks 5 to 8 average +7.5% (95% CI 2.3% to 12.7%) | Claim limited to weeks 7 and 8 together, +3.7% (−2.4% to 9.7%) |
| High | On-time rates of 80% at night and 67% by day were listed with no note that the promises differ | Night promises 15 minutes and day promises 10. On a 10-minute basis it is 28.4% against 66.6% | Both views are shown |
| High | It advised consolidating stores but never costed it | A CFO could not see what following the advice would change | Plan with ranges, break-even points and a stopping rule |
| High | It did not explain why two cities lose so much | Naming the cities is not an explanation | Customers order at the same rate everywhere; the gap is customers per store |
| High | It said the 86% repeat rate cannot prove a habit, but did not test it | It is the centre of Growth's argument | Compared with a no-habit model: 83.1% expected, 83.3% actual |
| High | The dashboard was dense and did not lead with its conclusions | Slow to answer the obvious questions | Seven pages, each led by its conclusion |
| High | The assistant recognised only named metrics | It could not compare, explain or simulate | Fixed calculations for comparisons, scenarios and follow-ups; refuses the rest |
| Medium | Daytime displacement had two comparisons | One was biased by its own grouping, as the report said | Seven comparisons, including a before-launch placebo |
| Medium | The experiment had no joint balance check, corrected p-values, detectable effect size or city effects | Several outcomes tested at once can mislead | All added, with five estimation methods |
| Medium | The forecast compared three methods on four test points | The report itself called the choice uncertain | Ten methods, 29 starting dates; range coverage measured |
| Medium | Checks that found nothing were only partly recorded | A reviewer cannot tell "clean" from "not checked" | 25 checks listed, including those with zero rows |
| Medium | The filter test compared the dashboard's file with itself | It could not catch an error in the model | Hand-worked cases, raw-data recalculation and 11,340 filter combinations |
| Low | Scripts and tables all sat in the root folder | Hard to find anything | `sql/`, `src/`, `dashboard/`, `reports/`, `outputs/`, `tests/`, `docs/` |

## Still open

- **The store plan is untested.** No store was closed in the data, so the 10% order loss is an assumption.
- **The value of opening at night is unknown.** Every customer had access. It needs a test that switches night service off in some areas.
- **The balance check is not perfect.** Account age differs slightly between groups (p = 0.009 alone, 0.080 after correction). Adjusting for it leaves the result unchanged.
- **Riders may be shared.** Extra free orders could slow paying customers' deliveries. On-time rates are equal in both groups, but that does not rule it out.
- **Eight weeks is short.** The forecast has never seen a festival or a season.
- **The checks are not independent reviews.** SQL and pandas were written separately but from the same reading of the brief, so a shared misreading is possible.
