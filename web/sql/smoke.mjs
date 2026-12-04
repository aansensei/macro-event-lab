// Run the shipped WebAssembly and browser database setup with actual public data.
// This checks SQL execution in Node; browser workers and layout need a browser check.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { prepareDatabase } from "./setup.ts";
import { limitedSql, readSqlResult, SQL_EXAMPLES, SQL_ROW_LIMIT } from "../src/lib/sqlQuery.ts";

const require = createRequire(import.meta.url);
const duckdb = require("@duckdb/duckdb-wasm/dist/duckdb-node-blocking.cjs");
const dist = new URL("./node_modules/@duckdb/duckdb-wasm/dist/", import.meta.url);
for (const variant of ["mvp", "eh"]) {
  const bundles = { mvp: { mainModule: fileURLToPath(new URL("duckdb-mvp.wasm", dist)) } };
  if (variant === "eh") bundles.eh = { mainModule: fileURLToPath(new URL("duckdb-eh.wasm", dist)) };
  const db = await duckdb.createDuckDB(bundles, { log() {} }, duckdb.NODE_RUNTIME);
  await db.instantiate();
  db.open({ maximumThreads: 1 });
  const connection = db.connect();
  try {
    const load = async (name) => new Uint8Array(await readFile(new URL(`../public/data/${name}.csv`, import.meta.url)));
    await prepareDatabase(db, connection, load, new AbortController().signal);
    for (const example of SQL_EXAMPLES) {
      const result = connection.query(limitedSql(example.sql));
      assert.ok(result.numRows > 0 && result.numRows <= SQL_ROW_LIMIT);
      const formatted = readSqlResult(result);
      assert.equal(formatted.rows.length, result.numRows);
      if (example.value === "forecasts" || example.value === "revisions") {
        assert.match(formatted.rows[0][0], /^\d{4}-\d{2}-\d{2}$/);
      }
      console.log(`${variant}: ${example.value}: ${result.numRows} rows`);
    }
    assert.deepEqual(readSqlResult(connection.query("SELECT DATE '2026-09-01' AS d, NULL::DATE AS missing")), {
      columns: ["d", "missing"], rows: [["2026-09-01", "NULL"]], truncated: false,
    });
    assert.equal(connection.query(limitedSql("SELECT * FROM range(1000)")).numRows, SQL_ROW_LIMIT + 1);
    assert.deepEqual(readSqlResult(connection.query("SELECT 1 AS value, 2 AS value")), {
      columns: ["value", "value"], rows: [["1", "2"]], truncated: false,
    });
    assert.deepEqual(readSqlResult(connection.query("SELECT 0 AS zero, NULL AS missing, 9007199254740993::BIGINT AS big")), {
      columns: ["zero", "missing", "big"], rows: [["0", "NULL", "9007199254740993"]], truncated: false,
    });
    const bounded = readSqlResult(connection.query("SELECT * FROM range(1000)"));
    assert.equal(bounded.rows.length, SQL_ROW_LIMIT);
    assert.deepEqual(bounded.rows.at(-1), ["199"]);
    assert.equal(bounded.truncated, true);
    assert.throws(() => connection.query("SET enable_external_access=true"));
    assert.throws(() => connection.query("SELECT * FROM read_csv('arena_scores.csv')"));
    assert.throws(() => connection.query(limitedSql("SELECT * FROM missing_table")));
    assert.equal(connection.query(limitedSql("SELECT COUNT(*) AS n FROM arena_scores")).numRows, 1);
    const aborted = new AbortController();
    aborted.abort();
    await assert.rejects(prepareDatabase(db, connection, load, aborted.signal));
  } finally { connection.close(); }
}
console.log("Both WebAssembly variants passed. Browser acceptance remains separate.");
