# AisleFlow data audit

**Decision:** keep missing stock out of the replenishment calculation. The [migrated inventory snapshot](../public/data/mart_inventory_risk.parquet) preserves old reported balances, including zeros it cannot verify. The [sales mart](../public/data/mart_sales_daily.parquet) is unchanged. See the [rebuild record](SNAPSHOT_REBUILD.md) and [machine-readable provenance](../public/data/snapshot_provenance.json) for what was and was not reconstructed.

| Check | Result |
|---|---:|
| Sales rows | 123,928 |
| Sales coverage, 2025-06-01 through 2026-04-24 inclusive | 326 observed dates in 328 calendar days |
| Missing sales dates (not proof of zero demand) | 2025-11-27 and 2025-12-25 |
| Inventory rows at store–product grain | 50,447 |
| Duplicate excess at declared sales grain / inventory grain | 0 / 0 |
| Missing sales key/date or inventory key | 0 |
| Sales rows with any negative sales, units or COGS | 5,827 |
| Positions with any negative current or prior units/day, or recent sales | 260 |

## Inventory decision queue

| Result at default 14-day coverage | Positions | Units of positive coverage gap |
|---|---:|---:|
| Unknown inventory: legacy zero unverified | 10,183 | Not calculated |
| Review data: negative known balance or negative current units/day | 699 | Not calculated |
| Critical | 18 | 51 |
| Low stock | 84 | 87 |
| Healthy / excess | 3,852 / 35,611 | 0 |

**102 positions, 138 scenario units** have a positive gap. There are no confirmed zero-stock positions in this migration; unknown is not evidence of availability either. The 260 negative-feature cases in the first table may overlap other rows and are not an additional stock category. Historical screenshots predating this migration do not certify current queue totals. [Two actual rows and the SQL to check them](DEMO_GUIDE.md#two-positions-two-actions).

## Forecast evidence

- **[Next observed sales date](../public/data/forecast_evaluation.json):** 270 holdouts. Moving average RMSE 280.01 units and WAPE 47.3%; linear trend RMSE 280.84 and WAPE 49.3%. The baseline remains in the app.
- **[28 calendar days](../public/data/forecast_horizon28.json):** a separate benchmark of network net units. On three final 28-day holdouts, the prior-week seasonal model achieved 36.43% WAPE versus 46.16% for the moving average. It was not promoted to the app and is not a SKU-level result.

Negative recorded activity can reflect returns or adjustments; these files do not distinguish each event. The units above are a coverage calculation before supplier constraints, not placed orders, measured savings or lost sales.
