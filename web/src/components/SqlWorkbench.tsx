import { useEffect, useId, useRef, useState } from "react";
import { limitedSql, loadSqlSession, SQL_EXAMPLES, SQL_LOAD_TIMEOUT_MS, SQL_ROW_LIMIT, SQL_TIMEOUT_MS, type SqlResult, type SqlSessionFactory } from "../lib/sqlQuery";
import { Select } from "./Select";

export function SqlWorkbench({ createSession = loadSqlSession }: { createSession?: SqlSessionFactory }) {
  const id = useId();
  const [example, setExample] = useState<string>(SQL_EXAMPLES[0].value);
  const [sql, setSql] = useState<string>(SQL_EXAMPLES[0].sql);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("Choose an example or write a SELECT query.");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<SqlResult | null>(null);
  const active = useRef<AbortController | null>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; active.current?.abort(); };
  }, []);

  async function run() {
    if (active.current) return;
    let query: string;
    try { query = limitedSql(sql); } catch (failure) {
      // a refused query shows only its reason, never the table of the query before it
      setResult(null); setMessage("The query did not run.");
      setError(failure instanceof Error ? failure.message : "Check the query."); return;
    }
    const controller = new AbortController();
    active.current = controller;
    setBusy(true); setError(null); setResult(null); setMessage("Loading the public tables and running your query.");
    let timedOut = false;
    let timer = window.setTimeout(() => { timedOut = true; controller.abort(); }, SQL_LOAD_TIMEOUT_MS);
    let session: Awaited<ReturnType<SqlSessionFactory>> | undefined;
    try {
      const cancelled = new Promise<never>((_, reject) => controller.signal.addEventListener("abort", () => reject(new DOMException("Cancelled", "AbortError")), { once: true }));
      const opening = createSession(controller.signal);
      void opening.then((opened) => { if (controller.signal.aborted) opened.close(); }, () => {});
      session = await Promise.race([opening, cancelled]);
      window.clearTimeout(timer);
      timer = window.setTimeout(() => { timedOut = true; controller.abort(); }, SQL_TIMEOUT_MS);
      if (mounted.current) setMessage("Running your query.");
      const answer = await Promise.race([session.query(query), cancelled]);
      if (mounted.current && !controller.signal.aborted) {
        setResult(answer); setMessage(answer.truncated ? `Showing the first ${SQL_ROW_LIMIT} rows. Narrow the query to see a smaller result.` : `${answer.rows.length} ${answer.rows.length === 1 ? "row" : "rows"} returned.`);
      }
    } catch (failure) {
      if (!mounted.current) return;
      if (controller.signal.aborted) setMessage(timedOut
        ? session ? "Query stopped after 15 seconds. Try a smaller query." : "Loading stopped after 60 seconds. Check your connection and try again."
        : "Query cancelled.");
      else { setMessage("The query did not finish."); setError(failure instanceof Error ? failure.message : "The query could not run. Try again."); }
    } finally {
      window.clearTimeout(timer); session?.close();
      if (active.current === controller) active.current = null;
      if (mounted.current) setBusy(false);
    }
  }

  return <details className="sql-workbench">
    <summary>Query the tables in this browser</summary>
    <p>Explore the public tables with SQL. Your query stays in this browser. Loading starts when you press Run query. The first run downloads the engine, about 36 to 41 MB before compression.</p>
    <div className="sql-toolbar"><Select label="SQL example" value={example} options={SQL_EXAMPLES.map((item) => ({ value: item.value, label: item.label }))} onChange={(value) => {
      const chosen = SQL_EXAMPLES.find((item) => item.value === value);
      if (chosen) { setExample(value); setSql(chosen.sql); }
    }} /></div>
    <label htmlFor={id} className="t-label">SQL query</label>
    <textarea id={id} className="sql-editor" value={sql} onChange={(event) => setSql(event.target.value)} spellCheck={false} maxLength={10000} aria-describedby={`${id}-help`} />
    <p className="t-micro muted" id={`${id}-help`}>Tables: arena_scores, arena_forecasts, revisions. Units and column definitions are listed below. Results show up to {SQL_ROW_LIMIT} rows.</p>
    <div className="sql-actions"><button type="button" className="play-btn" disabled={busy} onClick={() => void run()}>{busy ? "Running query" : "Run query"}</button>
      {busy && <button type="button" className="play-btn" onClick={() => active.current?.abort()}>Cancel query</button>}</div>
    <p role="status" className="t-micro muted">{message}</p>
    {error && <p role="alert" className="state-banner">{error}</p>}
    {result && (result.rows.length === 0 ? <p>No rows match this query.</p> : <div className="sql-results" tabIndex={0} role="region" aria-label="SQL query results">
      <table><caption>Query results{result.truncated ? ` (first ${SQL_ROW_LIMIT} rows)` : ""}</caption>
        <thead><tr>{result.columns.map((column, index) => <th key={index} scope="col">{column}</th>)}</tr></thead>
        <tbody>{result.rows.map((row, index) => <tr key={index}>{row.map((value, column) => <td key={column}>{value}</td>)}</tr>)}</tbody>
      </table></div>)}
  </details>;
}
