export const SQL_ROW_LIMIT = 200;
export const SQL_TIMEOUT_MS = 15000;
export const SQL_LOAD_TIMEOUT_MS = 60000;
export const SQL_EXAMPLES = [
  { value: "scores", label: "GDP forecast errors", sql: 'SELECT contestant, n, mae, rmse\nFROM arena_scores\nWHERE target = \'gdp\' AND "window" = \'all\'\nORDER BY contestant' },
  { value: "forecasts", label: "Recent inflation forecasts", sql: "SELECT period, contestant, forecast, first_print, error\nFROM arena_forecasts\nWHERE target = 'cpi'\nORDER BY period DESC, contestant\nLIMIT 30" },
  { value: "revisions", label: "Payroll revisions", sql: "SELECT period, first_print, latest, latest - first_print AS revision\nFROM revisions\nWHERE series = 'payrolls'\nORDER BY period DESC\nLIMIT 20" },
] as const;

export interface SqlResult { columns: string[]; rows: string[][]; truncated: boolean }
export interface SqlSession { query(sql: string): Promise<SqlResult>; close(): void }
export type SqlSessionFactory = (signal: AbortSignal) => Promise<SqlSession>;

const ARROW_DATE_TYPE_ID = 8;

function formatSqlCell(value: unknown, typeId?: number): string {
  if (value === null || value === undefined) return "NULL";
  if (typeId === ARROW_DATE_TYPE_ID) {
    if (value instanceof Date && Number.isFinite(value.getTime())) return value.toISOString().slice(0, 10);
    if (typeof value === "number" && Number.isFinite(value)) {
      const date = new Date(value);
      if (Number.isFinite(date.getTime())) return date.toISOString().slice(0, 10);
    }
  }
  return String(value);
}

export function readSqlResult(table: {
  numRows: number;
  schema: { fields: readonly { name: string; type?: { typeId?: number } }[] };
  getChildAt(index: number): { get(index: number): unknown } | null;
}): SqlResult {
  const columns = table.schema.fields.map((field) => field.name);
  const typeIds = table.schema.fields.map((field) => field.type?.typeId);
  const vectors = columns.map((_, index) => table.getChildAt(index));
  const rows = Array.from({ length: Math.min(table.numRows, SQL_ROW_LIMIT) }, (_, row) => vectors.map((vector, column) => (
    formatSqlCell(vector?.get(row), typeIds[column])
  )));
  return { columns, rows, truncated: table.numRows > SQL_ROW_LIMIT };
}

export function sqlEngineUrl(base: string, pageUrl: string): string {
  return new URL(`${base}sql/engine.js`, pageUrl).href;
}

export function limitedSql(query: string): string {
  const sql = query.trim().replace(/;\s*$/, "");
  if (!sql || sql.length > 10000) throw new Error("Enter a query of 1 to 10000 characters.");
  if (!/^(select|with)\b/i.test(sql) || sql.includes(";")) throw new Error("Use one SELECT query, optionally starting with WITH. Omit semicolons inside the query.");
  return `SELECT * FROM (${sql}\n) AS query_result LIMIT ${SQL_ROW_LIMIT + 1}`;
}

export async function loadSqlSession(signal: AbortSignal): Promise<SqlSession> {
  signal.throwIfAborted();
  const address = sqlEngineUrl(import.meta.env.BASE_URL, document.baseURI);
  const engine = await import(/* @vite-ignore */ address) as { createSession: SqlSessionFactory };
  signal.throwIfAborted();
  return engine.createSession(signal);
}
