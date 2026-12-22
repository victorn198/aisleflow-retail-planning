# AisleFlow Retail Planning

**Which store–product shortage should a planner act on first?** A store with a **confirmed** zero and recent sales may need replenishment. Negative or unverified stock requires a count before a quantity can be proposed. This dashboard separates those decisions using historical sales and an inventory snapshot, not a live ERP.

**[Open the interactive dashboard](https://aisleflow-retail-planning.pages.dev/)** · [See the two worked examples](docs/DEMO_GUIDE.md#two-positions-two-actions) · [Português](README.pt-BR.md)

The public URL opens the deployed version; the screenshot below is historical, not evidence of the revised inventory counts. For changes on this branch, run the local bundle; a Git commit does not publish to Cloudflare.

![Operations Command: retail planning scope, sales trends and exceptions](docs/images/en/operations-command.png)

## A one-minute review

1. In **Operations Command**, select **30 days** and leave division, store and channel unfiltered. Sales for 26 March–24 April 2026 were **$659,113**, down **37.4%** from **$1,053,127** in the preceding 30 days. These are historical periods in the dataset, not the last 30 days from today. [Analysis and caveats](docs/ANALYSIS_READOUT.md).
2. Open **Inventory Risk**. Distinguish a negative balance from a missing stock observation rendered as zero in the older data product. Neither is a confirmed shortage. [Two store–product examples, including the arithmetic](docs/DEMO_GUIDE.md#two-positions-two-actions).
3. In **Replenishment Simulator**, vary the coverage assumptions and compare the scenario. Supplier lead times, minimum order quantities and service targets are not given by the source. The result is **not a purchase order or a claim of savings**.

## What can be checked

| Question | Evidence |
| --- | --- |
| Does a more complex demand forecast earn its place? | For the [next observed sales date](public/data/forecast_evaluation.json), the linear trend did not beat the moving average on RMSE across 270 holdouts. For [28 calendar days](public/data/forecast_horizon28.json), repeating the prior week beat the average on the three final holdouts (WAPE 36.43% vs 46.16%). This benchmark did not change the dashboard model. |
| At what grain are the decisions made? | [Published data](public/data/) contains 123,928 rows in the daily sales mart and 50,447 store–product inventory positions. Dates and channels describe sales; snapshot stock is not a historical channel balance. |
| Where do the numbers come from? | [Source and data audit](docs/DATA_AUDIT.md), [metric catalog](docs/METRIC_CATALOG.md) and [browser interface contract](src/CONTEXT.md). Negative quantities or sales may be returns or adjustments; the published daily mart does not identify each underlying event. |

## Run the dashboard locally

With Node.js 22.12+ and npm, from the repository root:

```bash
npm ci
npm run dev
```

Open the localhost URL printed by Vite. The checkout includes the prepared Parquet and JSON files; **no Python, raw CSV download, cloud account or database server is needed to start the demo**. Use `npm test` for frontend tests and `npm run build` for the production bundle.

**To rebuild or audit the data instead:** follow the [pipeline contract](pipeline/CONTEXT.md). Python and DuckDB produce the published Parquet/JSON from source CSVs. The browser queries the compact marts with DuckDB-WASM and renders the results with React and ECharts. The [dbt model](models/mart_inventory_risk.sql) is a separate projection, not the program that writes the browser's Parquet files.

[Complete dashboard guide](docs/DASHBOARD_GUIDE.md) · [Quality review](docs/DASHBOARD_QUALITY_REVIEW.md) · [Contributor map](CONTEXT.md)

**Source:** Jimmy Smith, [Retail Transactions and Stocks Data, version 1](https://data.mendeley.com/datasets/27x8mjm8k4/1), DOI `10.17632/27x8mjm8k4.1`, CC BY 4.0. The sample covers 40 stores and 2,326 products. Raw files stay outside Git.
