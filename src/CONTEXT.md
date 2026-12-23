# Interface | planned opening and live decisions

**Inputs.** The [opening artifact](../public/data/planning-opening.json) is only for unfiltered Command / last 30 days. [Provenance](../public/data/snapshot_provenance.json) records the two mart hashes. The [shared SQL](martQuery.ts) defines all scopes; [metric definitions](../docs/METRIC_CATALOG.md) explain what those numbers mean. For replenishment, start at the [store–product calculation](positionScenario.ts).

**Process.** [The app](App.tsx) checks the [prepared opening](planningOpening.ts) before showing it. If missing or stale it computes the live query or displays an explicit, retryable error. On any data interaction it queries the local [DuckDB client](duckdbClient.ts) and stays live, including after reset. Division/store/SKU scope affects inventory; sales period/channel do not turn a snapshot into historical observations.

**Outputs.** Bilingual retail views, keyboard/touch drills and the locally built `dist/`. Local build and publishing are distinct. The [runtime recipe](../scripts/vendor/duckdb/README.md) pins its assets; build staging allowlists the reviewed outputs.

**Check.** `npm ci && npm test && npm run build`, then `npx playwright install chromium && npm run test:e2e`. This exercises the built site, not the development server. For a managed local browser set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to its full executable path. The [opening parity test](../tests/e2e/opening.spec.ts) checks prepared vs live results and blocks third-party requests; [keyboard/retry tests](../tests/e2e/decision-access.spec.ts) cover mobile and desktop.

- Stakeholder-facing business definitions: `src/CalculationNotes.tsx`; audited examples: `tests/test_stakeholder_examples.py`; bilingual navigation: `tests/e2e/stakeholder.spec.ts`.
