// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { SQL_LOAD_TIMEOUT_MS, SQL_TIMEOUT_MS, type SqlResult, type SqlSessionFactory } from "../lib/sqlQuery";
import { SqlWorkbench } from "./SqlWorkbench";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
let host: HTMLDivElement, root: Root;
beforeEach(() => { host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.useRealTimers(); });

it("loads nothing before Run and renders real zero, NULL and escaped text values", async () => {
  const query = vi.fn().mockResolvedValue({ columns: ["value"], rows: [["0"], ["NULL"], ["<script>bad</script>"]], truncated: false });
  const close = vi.fn();
  const createSession = vi.fn<SqlSessionFactory>().mockResolvedValue({ query, close });
  await act(async () => root.render(createElement(SqlWorkbench, { createSession })));
  expect(createSession).not.toHaveBeenCalled();
  expect(host.querySelector("details")?.open).toBe(false);
  await act(async () => host.querySelector<HTMLButtonElement>(".sql-actions button")!.click());
  expect(query).toHaveBeenCalledWith(expect.stringContaining("LIMIT 201"));
  expect(close).toHaveBeenCalledTimes(1);
  expect(host.querySelectorAll("tbody tr")).toHaveLength(3);
  expect(host.querySelector("script")).toBeNull();
  expect(host.textContent).toContain("3 rows returned");
});

it("clears the earlier table when the next query is refused, and counts a single row in the singular", async () => {
  const query = vi.fn().mockResolvedValue({ columns: ["n"], rows: [["746"]], truncated: false });
  const createSession = vi.fn<SqlSessionFactory>().mockResolvedValue({ query, close: vi.fn() });
  await act(async () => root.render(createElement(SqlWorkbench, { createSession })));
  const run = () => host.querySelector<HTMLButtonElement>(".sql-actions button")!.click();
  await act(async () => run());
  expect(host.querySelector('[role="status"]')?.textContent).toBe("1 row returned.");
  const editor = host.querySelector("textarea")!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value")!.set!.call(editor, "DROP TABLE revisions");
    editor.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await act(async () => run());
  expect(host.querySelector('[role="alert"]')?.textContent).toContain("Use one SELECT query");
  expect(host.querySelector('[role="status"]')?.textContent).toBe("The query did not run.");
  expect(host.querySelector("table")).toBeNull();
  expect(query).toHaveBeenCalledTimes(1);
});

it("keeps no rows and truncated results distinct", async () => {
  const answer: SqlResult = { columns: ["value"], rows: [], truncated: false };
  const query = vi.fn().mockResolvedValue(answer);
  const createSession = vi.fn<SqlSessionFactory>().mockResolvedValue({ query, close: vi.fn() });
  await act(async () => root.render(createElement(SqlWorkbench, { createSession })));
  await act(async () => host.querySelector<HTMLButtonElement>(".sql-actions button")!.click());
  expect(host.textContent).toContain("No rows match");
  expect(host.querySelector("table")).toBeNull();
  query.mockResolvedValue({ columns: ["value"], rows: [["1"]], truncated: true });
  await act(async () => host.querySelector<HTMLButtonElement>(".sql-actions button")!.click());
  expect(host.textContent).toContain("Showing the first 200 rows");
});

it("cancels a running query, prevents duplicate runs and cleans up the worker session", async () => {
  const close = vi.fn(), query = vi.fn(() => new Promise<SqlResult>(() => {}));
  const createSession = vi.fn<SqlSessionFactory>().mockResolvedValue({ query, close });
  await act(async () => root.render(createElement(SqlWorkbench, { createSession })));
  const run = host.querySelector<HTMLButtonElement>(".sql-actions button")!;
  await act(async () => { run.click(); run.click(); });
  expect(createSession).toHaveBeenCalledTimes(1);
  expect(run.disabled).toBe(true);
  await act(async () => host.querySelectorAll<HTMLButtonElement>(".sql-actions button")[1]!.click());
  expect(host.textContent).toContain("Query cancelled");
  expect(close).toHaveBeenCalledTimes(1);
  expect(run.disabled).toBe(false);
});

it("stops slow initialization and closes a session that arrives after cancellation", async () => {
  vi.useFakeTimers();
  let resolve!: (value: { query: () => Promise<SqlResult>; close: () => void }) => void;
  const createSession: SqlSessionFactory = () => new Promise((done) => { resolve = done; });
  await act(async () => root.render(createElement(SqlWorkbench, { createSession })));
  await act(async () => host.querySelector<HTMLButtonElement>(".sql-actions button")!.click());
  await act(async () => { vi.advanceTimersByTime(SQL_LOAD_TIMEOUT_MS); });
  expect(host.textContent).toContain("Loading stopped after 60 seconds");
  const close = vi.fn();
  await act(async () => resolve({ query: vi.fn(), close }));
  expect(close).toHaveBeenCalledTimes(1);
});

it("reports loading failures and aborts active work on navigation", async () => {
  const createSession = vi.fn<SqlSessionFactory>().mockRejectedValueOnce(new Error("Table missing"));
  await act(async () => root.render(createElement(SqlWorkbench, { createSession })));
  await act(async () => host.querySelector<HTMLButtonElement>(".sql-actions button")!.click());
  expect(host.querySelector('[role="alert"]')?.textContent).toBe("Table missing");
  expect(host.querySelector('[role="status"]')?.textContent).toBe("The query did not finish.");
  let signal!: AbortSignal;
  createSession.mockImplementation((current) => { signal = current; return new Promise(() => {}); });
  await act(async () => host.querySelector<HTMLButtonElement>(".sql-actions button")!.click());
  await act(async () => root.render(null));
  expect(signal.aborted).toBe(true);
});

it("allows a slow first download and starts a separate query deadline after loading", async () => {
  vi.useFakeTimers();
  let resolve!: (value: { query: () => Promise<SqlResult>; close: () => void }) => void;
  const close = vi.fn();
  const query = vi.fn(() => new Promise<SqlResult>(() => {}));
  const createSession: SqlSessionFactory = () => new Promise((done) => { resolve = done; });
  await act(async () => root.render(createElement(SqlWorkbench, { createSession })));
  await act(async () => host.querySelector<HTMLButtonElement>(".sql-actions button")!.click());
  await act(async () => { vi.advanceTimersByTime(20000); });
  expect(host.textContent).not.toContain("stopped");
  await act(async () => resolve({ query, close }));
  expect(query).toHaveBeenCalledTimes(1);
  await act(async () => { vi.advanceTimersByTime(SQL_TIMEOUT_MS - 1); });
  expect(close).not.toHaveBeenCalled();
  await act(async () => { vi.advanceTimersByTime(1); });
  expect(host.textContent).toContain("Query stopped after 15 seconds");
  expect(close).toHaveBeenCalledTimes(1);
});

it("changes examples with the designed keyboard operated selector", async () => {
  await act(async () => root.render(createElement(SqlWorkbench)));
  await act(async () => host.querySelector<HTMLButtonElement>(".select-trigger")!.click());
  const list = host.querySelector<HTMLElement>('[role="listbox"]')!;
  await act(async () => list.dispatchEvent(new KeyboardEvent("keydown", { key: "End", bubbles: true })));
  await act(async () => list.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })));
  expect(host.querySelector<HTMLTextAreaElement>("textarea")?.value).toContain("FROM revisions");
});
