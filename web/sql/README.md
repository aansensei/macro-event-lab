# Browser SQL build

The public Data page keeps its static query examples unless a complete local SQL build is present and `VITE_SQL_ENABLED=true` is set. The actual WebAssembly passes a Node smoke check with the same setup and published tables. Browser workers and visual acceptance still need a browser check.

Install the separately pinned runtime and bundle its JavaScript, workers and WebAssembly files on the same origin:

```powershell
cd web
npm ci --prefix sql --ignore-scripts
npx tsc --noEmit --project sql/tsconfig.json
node sql/smoke.mjs
node scripts/buildSqlEngine.mjs
```

The version follows the DuckDB 1.5 documentation: https://duckdb.org/docs/1.5/clients/wasm/overview. The engine is loaded only after Run query. It copies the three published CSV tables into an in memory database, disables external access and locks the configuration before accepting a query. CSV uses the same exported data as the Parquet downloads and avoids a runtime Parquet extension download. No extension host is needed. Results are limited to 200 rows. Initialization has a 60 second deadline for the first download, followed by a separate 15 second query deadline. Cancellation or navigation terminates the worker.

Browser acceptance remains a separate check: worker and CSV loading, query errors, cancellation, timeout, and every example. Check both themes at 280, 402, 834 and 1366 pixels. Verify that all requests stay on the site origin and that no worker or WebAssembly request is made before Run query. The generated manifest records file sizes and hashes; incomplete or changed assets keep the feature unavailable.

Result cells are read by column position, preserving distinct values when column names repeat. The display conversion reads at most 200 rows and preserves zero, null and large integer values. Both WebAssembly variants exercise these cases in the smoke check.

Build the public site with `VITE_EDITION=public` and `VITE_SQL_ENABLED=true`. The generated `web/public/sql` directory and the separate runtime dependencies are local build products and are not committed. The Pages workflow installs, verifies both actual WebAssembly variants against the public tables, builds the runtime and explicitly enables the Data page control. Disabled public builds exclude the generated runtime assets. Browser worker and visual acceptance have not yet been completed.

The complete generated runtime is about 79 MB uncompressed. A visitor loads one WebAssembly variant, about 36 or 41 MB, plus its worker and the 46 KB compressed engine. The WebAssembly files compress to about 8.2 or 9.4 MB, but actual transfer depends on server compression. These assets are fetched only after a query is requested.
