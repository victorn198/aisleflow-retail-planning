# Browser analytics runtime

The browser fetches its Worker, engine and Parquet extension from **the same origin as the app**. No runtime CDN, third-party API or Cloudflare secret is needed. Only the specific published data files named in `scripts/site-assets.mjs` are staged; nothing else under `public/` is copied. Restart the dev server after refreshing the data products.

`npm ci` installs DuckDB-Wasm 1.32.0 from the lockfile. The native engine is DuckDB v1.4.3. Build/dev setup obtains the official [signed Parquet extension (wasm_mvp)](https://extensions.duckdb.org/v1.4.3/wasm_mvp/parquet.duckdb_extension.wasm) once. Its expected size is 2,867,304 bytes and SHA-256 is `0785c6c95d003eff4faa7b3b4b660f02c9c92f6d68d135ddf330d42e3a650600`. Mismatches fail the build; DuckDB's native signature checks remain enabled. The [upstream MIT notice](LICENSE) is included in the built site.

For an offline build, pre-install npm dependencies and either keep the checked extension under `node_modules/.cache/aisleflow/<sha256>.wasm` or set `AISLEFLOW_PARQUET_EXTENSION` to a local copy of that exact file. No extension binary is committed. Recheck version, native ABI, pinned digest, signature and browser smoke test together for each engine upgrade.

The baseline wasm_mvp member works without cross-origin isolation. The 39 MB engine is shipped as an opaque gzip asset which the browser decompresses before instantiation; no special server headers are required. The largest staged engine transfer is about 8.4 MiB, within the [Cloudflare Pages 25 MiB per-file limit](https://developers.cloudflare.com/pages/platform/limits/). A current browser supporting WebAssembly and DecompressionStream is required.
