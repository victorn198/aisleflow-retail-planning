# AisleFlow analysis readout

Snapshot: 2025-06-01 to 2026-04-24. The complete marts contain 123,928 sales rows and 50,447 store-product risk rows.

## Executive answer

In the latest 30 days, net sales were USD 659,113, down 37.4% from USD 1,053,127 in the preceding 30 days. Units fell 34.6% and transactions 34.8%, while gross margin remained effectively stable at 41.96% versus 41.84%. The decline is therefore primarily a volume problem in this sample, not a margin-rate collapse.

All divisions declined: Scholar Footwear -39.0%, Femme Footwear -32.9%, and Junior Apparel -40.7%. Scholar Footwear contributed USD 275,829 of the USD 394,014 total decline because it remains the largest division. The number of products with sales also fell from 1,841 to 1,538 (-16.5%), suggesting narrower active assortment alongside lower demand.

Across the full history, Scholar Footwear generates USD 7.34M, 70.0% of modeled sales. This concentration explains why its absolute movement dominates the network result, but the broad decline means it is not the only affected division.

## Inventory decision

Of 50,447 store–product positions, **10,183 have unknown stock**: the old snapshot did not distinguish missing from observed zero. Another **699 need data review** because their known balance or current demand is negative. Neither group gets a replenishment quantity. Among eligible positions, **102** have a positive 14-day coverage gap (**138 scenario units**): 84 low-stock positions account for 87 units; 18 critical positions account for 51. No stockout is confirmed in this snapshot. These are not sales, savings or orders.

A negative demand feature occurs on 260 positions across current units/day, previous units/day or recent sales. That is a diagnostic, not another 260 positions to add to the queue. The sales mart contains 5,827 rows with negative sales, units or COGS; the source does not establish whether each event was a return or adjustment. [Audit](DATA_AUDIT.md) · [Snapshot migration and limitations](SNAPSHOT_REBUILD.md).

## Forecast decision

There are 326 observed sales dates over 328 calendar days; 27 November and 25 December 2025 have no records. In the [next observed date evaluation](../public/data/forecast_evaluation.json), the 28-day moving average beat the linear trend on 270 holdouts (RMSE 280.01 vs 280.84 units; WAPE 47.3% vs 49.3%).

The [28-calendar-day network benchmark](../public/data/forecast_horizon28.json) answers a different question. Repeating the prior week, selected on development data, scored 36.43% WAPE versus 46.16% for the moving average across the three final 28-day windows. It was not deployed: this is retrospective network evidence, not validation by store or SKU.

## Recommended action sequence

1. Diagnose the broad 30-day volume decline by store, channel, and active assortment before changing margin or pricing policy.
2. Confirm unknown stock with a physical count and reconcile negative balances separately; only then evaluate a coverage gap.
3. Review Excess inventory separately from service risk; do not use one total to make both decisions.
4. Prioritize Scholar Footwear in absolute-impact analysis while retaining division-specific rates.
5. Use the 28-day moving-average forecast as a planning signal, not as an automatic purchase order.
6. Resolve return/adjustment semantics and negative demand records before setting production replenishment thresholds.

## Limits

Supplier lead time, service levels, minimum order quantities, carrying cost, lost sales, and purchase-order history are absent. Reorder quantities and scenarios therefore require operational confirmation. Sales represent the supplied dataset, not a live retailer.
