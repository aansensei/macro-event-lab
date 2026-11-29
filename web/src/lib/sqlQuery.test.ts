import { expect, it } from "vitest";
import { limitedSql, loadSqlSession, readSqlResult, sqlEngineUrl, SQL_EXAMPLES, SQL_ROW_LIMIT } from "./sqlQuery";

it("preserves duplicate column values, zero, null and exact large integers without reading hidden rows", () => {
  const reads: number[] = [];
  const values = [[0, null], [9007199254740993n, "<value>"]];
  const result = readSqlResult({
    numRows: 201, schema: { fields: [{ name: "value" }, { name: "value" }] },
    getChildAt: (column) => ({ get: (row) => { reads.push(row); return values[column]?.[row] ?? null; } }),
  });
  expect(result.columns).toEqual(["value", "value"]);
  expect(result.rows.slice(0, 2)).toEqual([["0", "9007199254740993"], ["NULL", "<value>"]]);
  expect(result.rows).toHaveLength(SQL_ROW_LIMIT);
  expect(result.truncated).toBe(true);
  expect(Math.max(...reads)).toBe(SQL_ROW_LIMIT - 1);
  expect(readSqlResult({ numRows: 0, schema: { fields: [] }, getChildAt: () => null })).toEqual({ columns: [], rows: [], truncated: false });
});

it("resolves the runtime beside the page under a repository base path", () => {
  expect(sqlEngineUrl("./", "https://example.test/macro-event-lab/?page=data")).toBe("https://example.test/macro-event-lab/sql/engine.js");
  expect(sqlEngineUrl("/", "https://example.test/?page=data")).toBe("https://example.test/sql/engine.js");
});

it("wraps one read query and requests one extra row to detect truncation", () => {
  expect(limitedSql(" SELECT 0 AS value; ")).toBe(`SELECT * FROM (SELECT 0 AS value\n) AS query_result LIMIT ${SQL_ROW_LIMIT + 1}`);
  expect(limitedSql("WITH x AS (SELECT 1) SELECT * FROM x")).toContain("WITH x AS");
  for (const item of SQL_EXAMPLES) expect(limitedSql(item.sql)).toContain("LIMIT 201");
});

it.each(["", " ", "DROP TABLE revisions", "SELECT 1; DELETE FROM revisions", "SET threads=10", "SELECT " + "x".repeat(10001)])("rejects unsupported input before loading the engine: %s", (sql) => {
  expect(() => limitedSql(sql)).toThrow();
});

it("does not load the runtime for an already cancelled request", async () => {
  const controller = new AbortController(); controller.abort();
  await expect(loadSqlSession(controller.signal)).rejects.toMatchObject({ name: "AbortError" });
});
