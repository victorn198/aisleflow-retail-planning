# Decision interface | change a retail interaction

**Inputs.** [Dashboard contract](types.ts), [metric definitions](../docs/METRIC_CATALOG.md), and [published data products](../public/data/). For a filter or drill, start with [queryMart.ts](queryMart.ts); for replenishment controls start with [innovation.tsx](innovation.tsx). Do not load raw CSVs or refit forecasting models for an interface-only change.

**Process.**
1. Trace one action from its control, through the query or local calculation, to the value shown. Keep a scenario distinct from the observed inventory and demand.
2. Change the owning component, query, or [localized copy](i18n.ts). Use the [dashboard guide](../docs/DASHBOARD_GUIDE.md) to compare the intended page and filter behavior.

**Outputs.** Updated source and focused tests for the affected interaction; when requested, `npm run build` produces the local `dist/` preview. Publish/deploy is a separate operation.

**Check.** After installing the locked dependencies, run `npm test` for analytical helpers. For a visible interaction use the [browser checks](../tests/e2e/app.spec.ts) with `npm run test:e2e` instead of treating a helper test as proof the control works.
