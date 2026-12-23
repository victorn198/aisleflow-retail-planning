# AisleFlow | how work moves

**Form: a pipeline with a browser client.** Two different grains feed one decision: the sales history estimates demand, while the store–product inventory snapshot constrains the replenishment scenario. A UI change need not download or rebuild either source.

1. [Build and validate retail products](pipeline/CONTEXT.md). The Python CLI produces a local DuckDB and the portable artifacts; the dbt model is a separate relational projection, not the generator of the shipped Parquet.
2. [Render and inspect decisions](src/CONTEXT.md). The browser opens a checked, precomputed decision from the same SQL as live filters. Its local interactive engine is loaded only when needed; it does not need a remote analytics API.

**Where a fact lives:** [source audit](docs/DATA_AUDIT.md) for provenance and limits; [model](docs/DATA_MODEL.md) for grain; [metric catalog](docs/METRIC_CATALOG.md) for business definitions; [dashboard guide](docs/DASHBOARD_GUIDE.md) for visible behavior. Link to the appropriate owner rather than copying definitions into a router.

**Handoff:** [public/data](public/data/) contains the versioned products. Review code and output diffs separately when refreshing them. Keep existing paths: Vite serves these assets, tests open them directly, and dbt resolves its model directory from [project configuration](dbt_project.yml).

**Presentation gate:** [First-paint builder](tools/build-opening.mjs) → [source and browser tests](.github/workflows/quality.yml). A successful local build or draft PR is not a deployment.

**Why this architecture?** [Measured first-paint decision and alternatives](docs/ARCHITECTURE_DECISION.md).

**Independent numerical gate**: upstream-raw status and source hashes are explicit in [v1 rules](audit/stakeholder_rules.v1.json). Run `python audit/verify_rules.py --prove-mutants` before changing calculations; the same gate and UI check run in CI. New affected rules need an independently derived reference and a failing counterexample.
