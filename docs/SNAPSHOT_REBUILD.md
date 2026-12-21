# What was rebuilt, and from which evidence?

The [source record](https://data.mendeley.com/datasets/27x8mjm8k4/1) attributes the retail sample to Jimmy Smith, DOI `10.17632/27x8mjm8k4.1`, CC BY 4.0. A citation is not a receipt for a fresh raw download. The original archive could not be retrieved during this review. The [snapshot manifest](../public/data/snapshot_provenance.json) identifies this release as a migration of previously checked-in products, not as a new import of Mendeley's CSV files.

| Question | Answer for the shipped snapshot |
|---|---|
| Where did sales go? | The sales Parquet is byte-for-byte unchanged from `d3b7b2a`. Its 123,928 rows are daily sales mart records, not the source transaction or inventory row count. |
| Which stock records survived? | The same 50,447 store–product positions. A recorded nonzero balance is retained as `legacy_reported`. A zero is ambiguous: the earlier build used zero both for absent data and for observed zero. The original stored value remains in `reported_on_hand`; `on_hand` and the order scenario are unavailable for those 10,183 positions. |
| Why did the queue shrink? | Verified recent demand windows use [D−27,D] and [D−55,D−28], where D is the sales cutoff. Negative demand or balance needs review. A valid zero-demand target is zero, not one. Of 50,447 positions, 699 require data review and 102 known positive-demand positions have a 14-day coverage gap totaling 138 units. No stockout can be **confirmed** from the ambiguous zeros. These are not purchase orders or a count of all true stockouts. |
| Why are previous metrics blank in the JSON? | Its totals cover the full sales history, so there is no comparable preceding full-history period. Shorter, complete windows can be compared by the browser. Inventory history does not exist in this legacy product. |

**Repeat the migration, without downloading data:** use a checkout containing the original commit (a full clone or prior checkout), open a detached worktree at that revision, and give the command that worktree’s `public/data/`:

```sh
git worktree add --detach ../aisleflow-old d3b7b2a23b37abc2225f5eb9d7e8f74c02db6513
python -m pipeline migrate-legacy --source ../aisleflow-old/public/data --products ../aisleflow-replay/public/data
python -m pipeline forecast-evaluate --workspace ../aisleflow-replay
python -m pipeline validate --products ../aisleflow-replay/public/data
```

The migration only accepts the three original file digests; use DuckDB 1.5.4 for byte-level reproduction. Git already preserves these inputs: do not check in another copy.

**Rebuild from actual CSVs:** `python -m pipeline build --sales <sales.csv> --inventory <inventory.csv> --workspace <new-dir> --with-forecast` builds the DuckDB database, data marts and both forecasts in staging before replacing output files. A shorter experimental CSV can still use a data-only build without `--with-forecast`, but is not a validated forecast release. The raw build hashes the supplied files; it does not certify who supplied them. It uses the latest inventory observation on or before the sales cutoff per store/product, includes inventory-only positions, rejects contradictory balances at the same latest observation, distinguishes missing balances from observed zero and never orders from a missing or negative input.

Use `python -m pipeline validate --products <new-dir>/public/data` for release acceptance. Both forecast reports must identify the precise sales Parquet they evaluated. When the published mart does not change, forecasting and validation can run without raw CSVs or a local database.
