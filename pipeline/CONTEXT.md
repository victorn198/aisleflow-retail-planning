# Retail pipeline | rebuild an evidence set

**Inputs.** For a refresh, the two local source CSVs are required: use the sales and inventory defaults or named overrides in [the CLI](./__main__.py). For checks only, use the already published marts; no raw download is needed. Consult the [data model](../docs/DATA_MODEL.md) before changing a key or introducing a join.

**Process.**
1. For a source refresh, run `python -m pipeline download` if the original CSVs are missing. Run `python -m pipeline build` to rebuild sales and inventory products.
2. For a forecast change, edit [the temporal backtest](forecast.py) and run `python -m pipeline forecast-evaluate` against the newly built local database. Do not substitute a shuffled train/test split.
3. If the relational projection changes, compare the [dbt select](../models/mart_inventory_risk.sql) and [schema tests](../models/schema.yml) against the published product. The Python build does not invoke dbt.

**Outputs.** The working database is local at `data/aisleflow.duckdb`. The browser receives [dashboard JSON](../public/data/dashboard.json), [daily sales](../public/data/mart_sales_daily.parquet), [inventory risk](../public/data/mart_inventory_risk.parquet), and [forecast evidence](../public/data/forecast_evaluation.json). Change the producer rather than editing generated numbers.

**Check.** Run `python -m pytest -q tests/test_pipeline.py tests/test_data_quality.py tests/test_forecast.py` and check the exit status before handing the products to the interface. These cover the published payload, mart grain, and temporal evaluation.
