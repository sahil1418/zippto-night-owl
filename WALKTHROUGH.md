# Interview walkthrough

Plain-English notes for explaining this project. Learn the ideas, not the sentences.

**Contents:** [60 seconds](#60-second-pitch) · [3 minutes](#3-minute-executive-walkthrough) · [5-minute demo](#5-minute-dashboard-demo) · [10 minutes, technical](#10-minute-technical-walkthrough) · [Three likely questions](#the-three-most-likely-questions) · [Decisions](#every-major-decision-and-why) · [SQL](#the-sql-explained) · [Statistics](#the-statistics-explained) · [Trade-offs](#business-trade-offs) · [Objections](#objections-you-may-hear) · [36 questions](#36-questions-with-answers) · [Mistakes to avoid](#mistakes-to-avoid) · [Cheat sheet](#cheat-sheet)

---

## 60-second pitch

> Zippto started delivering between midnight and 4 am in four cities. Growth wanted to expand because most night customers come back. The CFO thought every order lost money.
>
> Both are partly right. A night order actually earns ₹48.71 after the rider and packaging. But each store costs ₹2,300 a night, and there are only about 33 orders to share it. It needs 47. So Zippto loses ₹21.52 an order, ₹6.32 lakh in eight weeks.
>
> Half the customers got free delivery in a randomised test. They ordered 14.9% more, but it needed 66% to pay for itself.
>
> So my recommendation is: do not expand yet. Charge everyone ₹25, and run two night stores instead of four in Gurugram and in Hyderabad. On the model that turns a loss into a small profit of about ₹88,000 in eight weeks, if those two cities lose no more than about 10% of their orders.

## 3-minute executive walkthrough

**1. The problem (30 seconds).** Night looks popular: 17% of orders and an 86% repeat rate. But popular is not the same as profitable.

**2. Where the money goes (45 seconds).** Start with a ₹475 basket. Take off the discount, keep 22% as margin, add the delivery fee: ₹113.71. The rider costs ₹58 and packaging ₹7, which leaves ₹48.71. Then the store's ₹2,300 is shared across 33 orders, which is ₹70.23 each. Result: −₹21.52. *The order is fine. The store is too quiet.*

**3. Which cities (30 seconds).** Gurugram and Hyderabad make 84% of the loss. Their customers are not less keen; people order at the same rate in all four cities. Those cities simply have about 1,900 customers per night store, against about 3,600 in Bengaluru. A store needs about 3,200.

**4. Free delivery (30 seconds).** It brought 14.9% more orders, from people who already order at night. It brought no clear increase in new night buyers. It cost ₹2.63 lakh, and the effect shrank from 37% in week 1 to about 4% in the last two weeks.

**5. The decision (45 seconds).** Charge ₹25. Keep Bengaluru. Test Mumbai for four weeks. Run two stores each in Gurugram and Hyderabad. Stop night service in a city if it stays under 37 paid orders per store each night. The biggest risk is losing customers when stores close: the plan breaks even at 11% lost in Gurugram and 15% in Hyderabad.

## 5-minute dashboard demo

Open [the dashboard](https://zippto-night-owl-sahil1418.streamlit.app/) a few minutes early. Free hosting puts it to sleep when nobody uses it.

| Time | Page | Do | Say |
|---|---|---|---|
| 0:00 | Overview | Point at the recommendation | "The answer comes first, then the evidence." |
| 0:40 | Overview | Choose Hyderabad in the city filter | "Loss per order goes from ₹21.52 to ₹52.14. Every ratio is rebuilt from totals, not averaged." |
| 1:10 | Unit economics | Reset filters, show the bridge chart | "The order earns ₹48.71. The store cost turns it negative." |
| 1:50 | Unit economics | Scroll to customers per store | "Same demand per customer, half the customers per store." |
| 2:20 | Experiment | Point at the weekly chart | "It fades. I would not trust week 8 alone, because one week can only detect about 11%." |
| 3:00 | Forecast & scenarios | Move orders lost from 10% to 20% | "Still positive, but thin. This is the number I am least sure of." |
| 3:40 | Ask the data | Type *What if we charge ₹35?* | "It answers, and warns that ₹35 was never tested." |
| 4:15 | Ask the data | Type *How much revenue in Delhi?* | "It refuses. It would rather say no than invent a number." |
| 4:40 | Data & method | Show the reconciliation table | "SQL and pandas must agree or the build stops." |

**If the site fails:** open [Night-Owl.pdf](Night-Owl.pdf) and use the same order.

## 10-minute technical walkthrough

**Minutes 0 to 2: cleaning.** There are 340,249 raw rows. One system, `legacy_pos`, stamps UTC; the app stamps IST. City names have 13 spellings. The order of steps matters: first convert the time and take the city from the store, *then* remove duplicates. Doing it the other way finds only 1,133 of 3,702.

**Minutes 2 to 4: the ledger.** `sql/model.sql` first builds a calendar of 16 stores × 56 nights = 896 store-nights, and only then attaches orders. So a store with no orders on a night would still be charged. The cost adds to 896 × 2,300 = ₹20,60,800 exactly.

**Minutes 4 to 6: the experiment.** Randomisation was by customer, so analysis is by customer. All 42,000 are kept, including the roughly 79% who never ordered at night. The effect is +0.0966 orders per person, +14.9% (95% CI 10.0% to 19.7%). A Welch interval, a bootstrap, a regression, CUPED and capping heavy users all give nearly the same number.

**Minutes 6 to 7: habit.** An 86% repeat rate sounds like loyalty. But suppose each night customer orders at random at a steady rate. That model predicts 83.1% would repeat in the paid group. The real figure is 83.3%. So the repeat rate needs no habit to explain it.

**Minutes 7 to 8: forecast.** Ten methods were tested on weeks they had not seen. A 7-day average won, with 3.0% error over four weeks. The forecast is 14,152 orders, 95% range 13,199 to 15,116.

**Minutes 8 to 10: trust.** Tests run the SQL on a tiny dataset with known answers, recalculate from raw data, and compare 11,340 filter combinations with raw orders. Then name the weak point yourself: no store was closed, so the plan is a model.

---

## The three most likely questions

### 1. "Explain one cleaning decision."

> I fixed the time zone and city names before removing duplicates.
>
> The same order can appear twice: once from the app in IST, and once from the older system in UTC with a different city spelling. As text, the two rows look different. If you remove exact duplicates first, you catch 1,133. The other 2,569 stay in and get counted twice.
>
> I also measured what the time-zone error alone would do. The loss per night order would look like ₹34.19 instead of ₹21.52, and 17,710 rows would land in the wrong part of the day.

**Follow-up: "How do you know the UTC rows were really UTC?"** Before launch there was no night delivery. If you read those rows as IST, 3,438 delivered orders appear between midnight and 4 am *before* the service existed. After converting, there are none.

### 2. "How did you calculate contribution margin?"

> For each order: 22% of the basket after discount, plus the delivery fee, minus the rider, minus ₹7 packaging. At night I also subtract the store's share of ₹2,300.

| Step | Per night order |
|---|---|
| Basket (GMV) | ₹475.08 |
| Less discount | −₹10.84 |
| 22% margin on ₹464.24 | ₹102.13 |
| Plus average delivery fee | +₹11.58 |
| Less rider | −₹58.00 |
| Less packaging | −₹7.00 |
| **Left before store cost** | **₹48.71** |
| Less store cost (₹20,60,800 ÷ 29,343 orders) | −₹70.23 |
| **Contribution** | **−₹21.52** |

The average fee is ₹11.58, not ₹25, because about half the customers paid nothing.

**Follow-up: "What about refunds?"** The cost sheet does not mention them, so the official number follows the cost sheet. If all refunds are written off, the loss is ₹34.44. If discounts are also fully paid by Zippto, it is ₹42.89. The decision is the same in every version.

### 3. "Could the experiment result be wrong?"

> The lift itself is very unlikely to be chance. The interval is 10% to 20%, and five methods agree. But there are four honest cautions.
>
> **One,** account age was slightly uneven between the groups. Adjusting for it changes almost nothing.
> **Two,** both groups share riders, so extra free orders could have slowed the paying group. On-time rates are equal, but I cannot rule it out.
> **Three,** the effect shrinks over time, so 14.9% is not a forecast.
> **Four,** it answers a narrower question than people think. It tells us what the *fee* did. Everyone could order at night, so it cannot tell us whether opening at night was worthwhile.
>
> For the decision, the lift would have to be 66% to pay for itself. Even the top of the range is far below that.

---

## Every major decision, and why

| Decision | Why | What the other choice would do |
|---|---|---|
| Normalise before removing duplicates | Hidden duplicates only match after that | 2,569 duplicates stay in |
| Take city from the store | One clean value per store | Splits a city across spellings |
| Match refunds to the original order | Every refund is booked 6 hours later | Night refund rate becomes 3.71% instead of 2.72% |
| Follow the cost sheet, show refunds separately | It is the finance team's definition | Mixes two definitions in one number |
| Charge all 896 store-nights | An open store costs money even when quiet | Hides the cost of quiet nights |
| Keep customers who never ordered | They were randomised too | Lift becomes 12.97% and the comparison is no longer fair |
| Use the simplest forecast | It won on unseen data | More complex and less accurate |
| Two stores, not zero, in the two weak cities | Keeps the market and gives a real test | Closing gives +₹69,344 against +₹87,868 for the plan: close, so there is a stopping rule |
| AI may reword a question but never answers it | It cannot invent a number | More fluent, but risky with money |

## The SQL explained

**Step 1, load as text.** `created_at` stays text, because the final `Z` is the only sign that a row is in UTC. Let the database guess and the sign is lost.

**Step 2, normalise then de-duplicate.**
```sql
CASE WHEN ends_with(created_at, 'Z')
     THEN created_at::TIMESTAMPTZ::TIMESTAMP   -- UTC, shown in Indian time
     ELSE created_at::TIMESTAMP END AS ist     -- already Indian time
```
The session time zone is `Asia/Kolkata`, so the first line adds 5 hours 30 minutes. `SELECT DISTINCT *` runs only after this.

**Step 3, attach refunds.** A refund row has the id `O123-R`. Removing `-R` gives the parent. The refund then becomes a column on the original order, so it takes that order's hour and city.

**Step 4, build the calendar first.** `stores CROSS JOIN calendar` gives every store on every night. Orders are then joined with a `LEFT JOIN`, so a night with no orders still has a row and still has its cost.

**Step 5, share the cost.** ₹2,300 divided by that store's orders that night. A night with none becomes a row with zero orders and −₹2,300.

**Question 6 uses `sum(cm) / sum(qty)`, not `avg(cm)`,** because those zero-order rows must add cost without adding an order.

**Question 12 starts from `users` with a `LEFT JOIN` to orders.** Starting from orders would drop everyone who never ordered. `count(p.order_id)` counts orders; `count(DISTINCT u.customer_id)` counts people.

## The statistics explained

**Intention to treat.** Compare people by the group they were *put in*, not by what they did. Only this keeps the fairness that randomisation gave us.

**95% confidence interval.** If we repeated the test many times and built an interval each time, about 95% of those intervals would contain the true effect. Ours runs from 10.0% to 19.7%.

**P-value.** How surprising this result would be if the offer did nothing. For orders it is about 2 in 10 billion. It does *not* tell you whether the effect is worth the money.

**Welch's test.** Compares two averages without assuming the groups vary equally.

**Bootstrap.** Redraw customers from the data 4,000 times, recalculate each time, and look at the spread. It needs no bell-curve assumption.

**Sample ratio check.** 21,098 against 20,902. For a 50:50 split that gap is ordinary (p = 0.34), so assignment does not look broken.

**Multiple tests.** Test 14 things and one may look significant by luck. The p-values are raised to allow for this (Holm for the four main outcomes, Benjamini-Hochberg for the rest).

**Smallest detectable effect.** With one week of data the test can only reliably see a change of about 11%. So "week 8 shows zero" is weak evidence alone.

**No-habit model.** A Poisson model: each night customer orders at random at a steady rate. It is fitted to the paid group, and it predicts how many would order twice or more. If a habit were forming, real repeat would be clearly higher. It is not.

**Back-test.** Stand at a past date, forecast, compare with what happened, move forward, repeat. This stops you choosing a method because it fits the past nicely.

## Business trade-offs

- **Growth against margin.** Free delivery buys orders at ₹129 of lost contribution for each extra one. An order at ₹25 earns ₹62 before store cost. That is a bad exchange.
- **Two stores against none.** Two keeps the customers and gives a real test, but the gain is small. Hence the rule: under 37 paid orders per store, close.
- **Bengaluru against Mumbai.** Bengaluru turns positive at ₹25. Mumbai is close to zero and its range includes both profit and loss. So test Mumbai; do not celebrate it.
- **₹35 or ₹49.** Both look better on the model, but nobody was ever charged them. Test before using.
- **Fewer hours.** After 2 am a store still earns ₹452 a night before its own cost. Closing early helps only if it saves more than about 20% of the ₹2,300.

## Objections you may hear

**Growth: "86% come back. You are killing a habit."**
> Steady customers ordering at random would come back 83% of the time. In the paid group 83% did. Those customers are real and valuable, but the rate is not growing, and they already pay ₹25.

**Growth: "It lifted orders by 15%, and that is significant."**
> Yes, and it lost ₹2.63 lakh. Significant means real, not profitable.

**CFO: "Then close everything."**
> That does beat today's result. But Bengaluru makes about ₹75,000 at ₹25, so closing it throws money away. If the plan fails its test, closing is right.

**Operations: "Two stores cannot cover Gurugram."**
> You may be right. I have no distance data. That is why the plan states how many orders it can afford to lose: about 11%.

**Finance: "The ₹2,300 is mostly shared cost."**
> Then the saving is smaller. The plan needs at least 83% of it to stop. It is the first thing I ask finance to confirm. If the two cities also lose more orders than planned, the profit can disappear: 20% lost with 80% of cost stopping gives −₹74,474. That is still better than keeping four stores, at −₹3.68 lakh.

**Data scientist: "Your forecast is just an average."**
> Yes. It beat nine others on unseen data. There is no trend or weekday pattern for a complex model to use.

---

## 36 questions with answers

### Data
1. **What was hardest to notice?** Duplicates that look different because of time format and city spelling. 2,569 of 3,702.
2. **How many rows are in UTC?** 102,224, all from `legacy_pos`.
3. **What are the 900 orders with no customer?** All test orders. At first they looked like missing data; reading the rows showed `is_test = true`.
4. **Why remove cancelled orders?** Nothing was delivered or earned. Keeping them would make the loss look smaller, ₹18.67.
5. **Did two copies of an order ever disagree?** No. After normalising, no order id had two versions, so it did not matter which copy was kept.
6. **Is night 00:00 to 04:00 inclusive?** 00:00 to 03:59. An order at 04:00 is a day order. A test covers that edge.
7. **How do you know the cleaning is right?** Two separate versions, SQL and pandas, agree on 13 checks, and a tiny made-up dataset gives the answers I can work out by hand.

### Economics
8. **Why does night lose money?** Too few orders share each store's cost.
9. **What is break-even?** ₹2,300 ÷ ₹48.71 = 47 orders per store each night. At ₹25 for all it is ₹2,300 ÷ ₹61.99 = 37.
10. **Is any store profitable?** One of 16, SBEN01, by ₹637 over eight weeks. Treat that as zero.
11. **Which city is worst?** By loss per order, Hyderabad (−₹52.14). By total loss, Gurugram, by a small margin (−₹2.65 lakh against −₹2.64 lakh).
12. **Why not raise the basket size?** Hyderabad would need ₹715 instead of about ₹475. Small gains help but cannot fix it alone.
13. **Do day orders make money?** ₹97.17 each, but the cost sheet gives no store cost for the day. So it is not a like-for-like comparison.
14. **If you charge ₹25, do orders fall?** Yes, about 7%, and that is included. It comes from the paid group's real behaviour.
15. **What does ₹25 alone achieve?** The loss falls from ₹6.32 lakh to ₹3.68 lakh. Not enough alone.
16. **Where does +₹87,868 come from?** ₹25 for all, 12 stores, and 10% of orders lost in two cities. Bengaluru +75,430, Mumbai −6,086, Gurugram +2,228, Hyderabad +16,296.
17. **How sure are you of it?** Sampling error alone gives ₹33,573 to ₹1.42 lakh. The order loss is the larger unknown. At 20% lost it is ₹28,566.

### Experiment
18. **Unit of randomisation?** The customer. So the customer is the unit of analysis.
19. **Why not test each order?** One person's orders are related. Treating them as independent makes the interval too narrow.
20. **Why divide by assigned users, not buyers?** The offer might change *who* buys. Comparing buyers would compare two different kinds of people.
21. **Did it bring new night buyers?** Not detectably: 21.18% against 21.53%, p = 0.38. The interval runs from −0.43 to +1.14 points.
22. **So where did extra orders come from?** The same customers ordering more often: 3.47 against 3.07 per buyer.
23. **Was randomisation good?** Mostly. Size and past behaviour match. Account age differs slightly (p = 0.009 alone, 0.080 after correction), and adjusting for it changes nothing.
24. **Why did the lift fade?** Novelty is likely, but the data cannot prove why. New customers trying it early and then settling would look similar.
25. **Did free delivery increase day orders?** Not detectably. Over all 24 hours it still lost ₹7.47 per customer.
26. **Did you peek during the test?** I used one fixed eight-week window. I do not know whether Zippto looked earlier.
27. **What test comes next?** ₹25 against ₹35 and ₹49, judged on contribution per customer, not on orders.
28. **How would you measure the value of opening at night?** Switch it off in some matched store areas on rotating weeks and compare 24-hour contribution.

### Forecast and cannibalisation
29. **Do night orders replace day orders?** No clear sign in seven comparisons. In the worst case, 3.5% of night orders do, worth about ₹99,000.
30. **Can you prove that?** No. Everyone got night access together, so there is no untouched group.
31. **What is the forecast?** 14,152 orders over four weeks, 13,199 to 15,116, and a loss near ₹3.41 lakh if nothing changes.
32. **How good is the range?** On past data it contained the truth 97% of the time over 7 days and 88% over 28, but there were only 8 overlapping 28-day tests.

### Tools and AI
33. **How much did AI do?** Most of the code and first drafts. I set the brief and the rules. The README says so.
34. **Tell me about a mistake it made.** It wrote that the lift "fell to roughly zero", from week 8 alone. Pooling weeks 5 to 8 gives +7.5%, clearly above zero. The claim was corrected.
35. **Does the assistant use AI?** Only to understand wording. Fixed rules read the question first. If they cannot, an AI model rewords it, the page shows the new wording, and the rules calculate the answer. So a number never comes from AI, and if the AI service is down the assistant still works. It cannot run SQL.
36. **What would you do with more time?** Get delivery distances to choose which stores to keep, and confirm the ₹2,300 with finance. Both matter more than any further modelling.

---

## Mistakes to avoid

- **"Free delivery failed."** It raised orders. It failed to pay for itself.
- **"The effect disappeared."** Say: "it faded, and in weeks 7 and 8 I cannot tell it from zero."
- **"Night is faster than day."** Night has a 15-minute promise. On 10 minutes it is 28% against 67%.
- **"Closing two stores saves ₹2,300 a night each."** Say: "*up to* ₹2,300, if finance confirms."
- **"The plan will make ₹88,000."** Say: "is *modelled* to make."
- **"86% proves loyalty,"** or **"86% proves nothing."** It shows a stable group, not a growing habit.
- **"The two cities have weak demand."** Demand per customer is the same. Customers per store is the problem.
- **Claiming you wrote every line by hand.** The repository says otherwise.
- **Guessing.** "The data does not show that" is a strong answer.

## Cheat sheet

| Topic | Remember |
|---|---|
| Data | 340,249 raw rows → 316,981 delivered. 3,702 duplicates, 2,569 hidden. 102,224 UTC |
| Night | 29,343 orders, 16.89% of orders since launch, average ₹475.08 |
| Per order | +₹48.71 before store cost, −₹70.23 store cost, **−₹21.52** |
| Total | **−₹6.32 lakh** in eight weeks |
| Break-even | Needs 47, gets 33. At ₹25 for all: needs 37 |
| Cities | Gurugram + Hyderabad = 84% of the loss. About 3,200 customers needed per store |
| Experiment | 0.747 against 0.650, **+14.9%** (10.0 to 19.7). Needed **66%** |
| Cost of offer | ₹12.48 per customer, **₹2.63 lakh** |
| Fade | 37% in week 1; +22% in weeks 1 to 4; +7.5% in weeks 5 to 8; +3.7% in weeks 7 and 8 |
| Habit | Repeat 83.3% actual, 83.1% with no habit (paid group). 85.7% overall |
| Forecast | 14,152 orders (13,199 to 15,116) |
| Plan | **+₹87,868** at 10% lost; +₹28,566 at 20%; limits 11% Gurugram, 15% Hyderabad |
| Weakest point | No store was closed, so the plan is a model |

**One sentence to remember:** *the orders are fine; the stores are too quiet.*
