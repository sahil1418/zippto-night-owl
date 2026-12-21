# Three questions to rehearse

**Why did you normalize first?**

O0000129 is logged at 01:39:24Z and again at 07:09:24 local with a different city spelling. Both represent one day delivery. A raw exact-match filter would remove only 1,133 copies and leave another 2,569. I normalized with the store dimension and converted times before comparing all business fields. No conflicting ID survived. Refund IDs have a terminal -R and are matched separately.

**How did you calculate margin?**

On ₹475.08 of night GMV, subtract ₹10.84 of discounts before multiplying by 22%. Add ₹11.58 of delivery fees to get ₹113.71 of revenue. Riders and packaging take ₹65. The remaining ₹48.71 cannot cover ₹70.23 of allocated store cost. I generated every enabled store and date first, then reconciled the result to ₹2,060,800. I followed the cost sheet exactly and showed a separate refund sensitivity. The dashboard keeps the original allocations when filtering.

**Could the result be wrong?**

A buyer-only comparison selects people after treatment. I kept all 42,000 assignees and clustered the analysis by person. Pre-launch behavior looks similar. One small tenure imbalance survives a significance test, but controlling for tenure, city and pre-period usage barely changes the answer. The first four weeks outperform the last four even in a paired comparison. Shared rider capacity may contaminate controls. The experiment identifies a fee effect during launch, while the value of opening at night requires an availability holdout.

**What would you do next?**

Match comparable store catchments on prior demand, isolate overlap and randomize night availability by catchment and week at ₹25. Balance weekdays, allow for carryover and track 24-hour contribution including avoidable shifts. Predefine a minimum detectable effect using store-week variance before fixing duration. Monitor on-time deliveries, refunds and lost coverage. For habit, follow original arms after restoring the fee to both. A sustained difference then would be stronger evidence.
