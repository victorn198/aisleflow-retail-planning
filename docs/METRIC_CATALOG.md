# Metric catalog

| Metric | Grain | Definition |
|---|---|---|
| Net sales | Transaction line | Sum of source sales amount |
| Gross margin | Window | `(sales - COGS) / sales` |
| Average daily demand | Store-product | Units in last 28 source days divided by 28 |
| Target stock | Eligible store–product | Ceiling of 14 × recent daily demand in units. Zero demand implies zero target; an unknown or negative observation is not an order. |
| Reorder quantity | Eligible store–product | max(target units − on-hand, 0), computed **per position** and then added; surplus elsewhere does not cover a deficit. |
| Risk status | Store-product | Rules based on on-hand versus 7, 14, and 45 demand days |

Scenario outputs are not purchase orders and require lead time, service level, minimum order, and supplier constraints in production.

## Scenario eligibility and scope

The adjustable example operates only on the rows actually displayed, not every SKU in the filter. For each eligible store–product, target = ceiling(recent daily units × (lead days + safety days) × demand multiplier). Ceiling comes **after** using the unrounded velocity and **before** summing across positions. A confirmed on-hand zero is eligible. A missing inventory observation, negative balance or negative demand is marked for review, with no recommendation. An old zero created by filling a missing join cannot be distinguished from a real stockout; do not turn it into a purchase. Report the eligible and excluded counts. A date or sales-channel filter does not create inventory history or channel-level stock.

## The two historical forecast questions

- [Next observed date](../public/data/forecast_evaluation.json): 270 rolling, single-step observations for network-wide net units. The 28 observations are a **lookback**, not a validated forecast horizon. The 326 recorded sales dates span 328 calendar days; no rows exist on 27 Nov or 25 Dec 2025. Do not assume an unobserved date means zero sales. The moving average beat the linear-trend alternative here.
- [28 consecutive calendar days](../public/data/forecast_horizon28.json): [regenerate](../pipeline/planning_horizon.py) from the published daily sales mart with `python -m pipeline.planning_horizon`. At each origin, forecast all 28 days without using their actuals. One baseline repeats the mean of the previous 28 calendar days; the challenger repeats the last observed seven-day pattern four times. Both use the same dates. Skip the **entire window** if any of the 28 input or 28 target days is missing; record the omitted dates. The three skipped windows span the two gaps. Results do not describe those omitted periods.
- The six earliest scheduled origins form development and the three latest form holdout. Three development windows and all three holdouts were scoreable (84 days per phase). Select on pooled development RMSE only; require at least 5% lower RMSE to promote a challenger **within this comparison**. Then report MAE, RMSE and WAPE on the later holdout. WAPE divides the sum of absolute errors by the sum of absolute actuals; a zero denominator is undefined.
- The weekly challenger passed the development gate (RMSE 132.37 vs 221.97). On 31 Jan–24 Apr 2026 its holdout MAE was 124.61 units/day, RMSE 173.64 units/day and WAPE 36.43%, versus 157.88, 222.57 and 46.16% for the flat moving average. This is a retrospective candidate for a monitored trial; it neither replaces the app model nor establishes performance per store/SKU. Signed units are observed sales activity, not unmet demand.

### Stakeholder reconciliation
Every page exposes **Check these calculations / Conferir os cálculos** below the KPIs. The live scope is separate from immutable worked examples. The regression suite replays those examples against the two real Parquet marts and the forecast evaluation.
