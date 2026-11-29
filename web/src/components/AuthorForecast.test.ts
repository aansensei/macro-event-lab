// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it } from "vitest";
import type { AuthorRecord } from "../data/ledgerTrack";
import { AuthorForecast } from "./AuthorForecast";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
const record: AuthorRecord = { target: "payrolls", reference_period: "2026-11-01", forecast: 100,
  recorded_at_utc: "2026-11-28T06:00:00Z", release_date: "2026-12-04",
  note_path: "notes/2026-12-04_payrolls_november.md", note_sha256: "a".repeat(64), status: "pending" };

it("shows the recorded number, source and honest pending, scored and late states", async () => {
  const host = document.createElement("div"), root = createRoot(host);
  await act(async () => root.render(createElement(AuthorForecast, { record, unit: "thousands of jobs" })));
  expect(host.textContent).toContain("100.00 thousands of jobs");
  expect(host.textContent).toContain("Waiting for the first published number");
  expect(host.querySelector("a")?.getAttribute("href")).toContain("2026-12-04_payrolls_november");
  expect(host.querySelector("time")?.dateTime).toBe(record.recorded_at_utc);
  await act(async () => root.render(createElement(AuthorForecast, { record: { ...record, status: "scored" }, unit: "jobs" })));
  expect(host.textContent).toContain("Scored against the first published number");
  await act(async () => root.render(createElement(AuthorForecast, { record: { ...record, status: "late" }, unit: "jobs" })));
  expect(host.textContent).toContain("Excluded from scoring");
  await act(async () => root.unmount());
});
