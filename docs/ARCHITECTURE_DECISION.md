# Architecture decision: answer the opening question before loading the query engine

**Goal.** A retail planner should see the current exceptions first, then explore demand without treating unobserved inventory as stock to buy. The public demo must work on static hosting without sending queries to an analytics server. The material change is the calculation grain and the opening path, not a new framework.

| Option | Evidence and decision |
| --- | --- |
| Recalculate even the default scope in DuckDB-WASM | Flexible, but a cold browser loads the query engine, worker, extension and marts just to show the same initial view. Keep it for drill/filter; do not charge that cost on first paint. |
| Materialize just the default Command scope, then query the real marts | **Chosen.** The opening is derived with exactly the [same deployed query](../src/martQuery.ts). Native DuckDB computes the artifact, and the browser checks its source hashes against the release's provenance. Every non-default data interaction remains live. |
| Replace Parquets/SQL wholesale with a JavaScript array engine | Bounded probe on the base marts: 1,123,306 bytes of Parquet versus 18,970,730 bytes of plain minified JSON row arrays (2,131,672 bytes gzipped). Shared metric definitions and explicit grains matter; transferring every row and reimplementing every SQL rule is unnecessary for one opening scope. |
| Add a server/API, or replace React with a server-rendered framework | Neither eliminates the traceability or position-level calculation problem. There is no authenticated write path or multi-user transaction here. Revisit if fresh operational feeds, purchase approvals or access controls become requirements. |

### Matched cold-browser measurement

Local production build on the same machine and data, Chromium, 390×844, three fresh contexts per path, alternating execution order. Wall time until the five KPIs and decision strip were drawn. The local static server supported byte ranges and did not add HTTP compression. Excluding overhead like HTTP headers:

| First screen | Wall times (ms) | Median | Requests | Response body bytes |
| --- | --- | ---: | ---: | ---: |
| Prepared and source-matched | 173, 216, 504 | 216 ms | 10 | 1,087,636 |
| Same unfiltered scope, forcing live recalculation | 1,518, 1,865, 1,995 | 1,865 ms | 15 | 14,777,637 |

The same five KPIs appeared on all six runs. The prepared path requested no engine or Parquet. This is a comparison of local paths, **not** a production mobile latency promise. The prepared result is not an interactive fallback: failed filters hide the previous numbers. [Browser checks](../tests/e2e/opening.spec.ts) compare the prepared figures and detail rows to the actual live scope after a 7-day filter and reset.

### Recheck the decision

Use the [pipeline contract](../pipeline/CONTEXT.md) and [interface contract](../src/CONTEXT.md). Only one scope is precomputed: expanding this to many filter combinations would add artifacts and invalidation complexity. Every shipped file stays under the static host's [25 MiB per-file limit](https://developers.cloudflare.com/pages/platform/limits/). Local computation and checking do not deploy the site. The [snapshot rebuild](SNAPSHOT_REBUILD.md) distinguishes the source attribution from what can be independently verified about this release.
