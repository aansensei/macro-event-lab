// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";

import { OPEN_DATA_FILES } from "../lib/openData";
import { Data } from "./Data";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});

afterEach(async () => {
  await act(async () => root.unmount());
  host.remove();
});

it("renders the lead sentence, Parquet and CSV links in order, sizes table, query section, and attribution", async () => {
  const sizes = {
    "arena_forecasts.parquet": 12000,
    "arena_forecasts.csv": 48000,
    "arena_scores.parquet": 3200,
    "arena_scores.csv": 8400,
    "revisions.parquet": 6400,
    "revisions.csv": 19200,
  };
  await act(async () => root.render(createElement(Data, { fileSizes: sizes })));
  expect(host.querySelectorAll("h1")).toHaveLength(1);
  expect(host.textContent).toContain("Open data");
  expect(host.textContent).toContain(
    "Analytical tables are published as Parquet: typed, compressed and columnar. CSV copies are provided for spreadsheet programs.",
  );
  for (const entry of OPEN_DATA_FILES) {
    expect(host.textContent).toContain(entry.title);
    const pqLink = host.querySelector<HTMLAnchorElement>(`a[href="data/${entry.parquet}"]`);
    const csvLink = host.querySelector<HTMLAnchorElement>(`a[href="data/${entry.file}"]`);
    expect(pqLink).not.toBeNull();
    expect(csvLink).not.toBeNull();
    expect(pqLink?.textContent).toContain("Recommended for analysis");
    expect(csvLink?.textContent).toContain("For spreadsheets");
    const links = Array.from(pqLink!.parentElement!.querySelectorAll("a"));
    expect(links.indexOf(pqLink!)).toBeLessThan(links.indexOf(csvLink!));
  }
  expect(host.textContent).toContain("File sizes");
  expect(host.textContent).toContain("11.7 KB");
  expect(host.textContent).toContain("46.9 KB");
  expect(host.textContent).toContain("Query it without downloading");
  expect(host.textContent).toContain(
    `SELECT contestant, rmse FROM 'https://aansensei.dev/macro-event-lab/data/arena_scores.parquet' WHERE target = 'gdp' AND "window" = 'all' ORDER BY rmse;`,
  );
  expect(host.textContent).toContain("polars.read_parquet");
  expect(host.textContent).toContain("DuckDB reads only the columns it needs");
  expect(host.textContent).toContain("Survey of Professional Forecasters");
  expect(host.textContent).toContain("Federal Reserve Bank of Philadelphia");
  expect(host.textContent).toContain("Results are preliminary. No file ranks the contestants.");
});

it("makes the monitoring export discoverable with its schema and no invented Parquet download", async () => {
  await act(async () => root.render(createElement(Data, { fileSizes: { "monitoring.csv": 4096 } })));
  const heading = host.querySelector("#data-monitoring");
  const section = heading?.closest("section");
  expect(heading?.textContent).toBe("Model monitoring windows");
  expect(host.querySelector('a[href="#data-monitoring"]')).not.toBeNull();
  expect(section?.querySelector('a[href="data/monitoring.csv"]')?.getAttribute("download")).toBe("monitoring.csv");
  expect(host.querySelector('a[href="data/monitoring.parquet"]')).toBeNull();
  expect(Array.from(section!.querySelectorAll("tbody th")).map((cell) => cell.textContent)).toEqual([
    "target", "contestant", "kind", "start", "end", "n", "rmse", "mae", "naive_rmse",
    "naive_mae", "coverage_90", "coverage_90_lo", "coverage_90_hi", "mean_width", "flagged",
  ]);
  expect(section?.textContent).toContain("identical periods");
  expect(section?.textContent).toContain("unrounded Wilson upper bound");
  const sizeRow = Array.from(host.querySelectorAll("tr")).find((row) => row.textContent?.includes("4.0 KB"));
  expect(sizeRow?.textContent).toContain("Not published");
  expect(sizeRow?.textContent).toContain("Model monitoring windows");
});

it("keeps the monitoring dictionary but withholds its download in older builds without that export", async () => {
  await act(async () => root.render(createElement(Data, { fileSizes: {} })));
  const section = host.querySelector("#data-monitoring")?.closest("section");
  expect(section?.textContent).toContain("This export is not available in this build");
  expect(section?.querySelector("table")).not.toBeNull();
  expect(host.querySelector('a[href="data/monitoring.csv"]')).toBeNull();
});

it("offers the Tableau snapshot with its size, recipe and limitations only when the archive exists", async () => {
  await act(async () => root.render(createElement(Data, { fileSizes: { "tableau_starter.zip": 2048 } })));
  const section = host.querySelector("#data-tableau")?.closest("section");
  expect(section?.querySelector('a[href="data/tableau_starter.zip"]')?.getAttribute("download")).toBe("tableau_starter.zip");
  expect(section?.textContent).toContain("2.0 KB");
  expect(section?.textContent).toContain("historical replay");
  expect(section?.textContent).toContain("separate data sources");
  expect(section?.textContent).toContain("does not contain a finished workbook");
  expect(host.querySelector('a[href="#data-tableau"]')).not.toBeNull();
  await act(async () => root.render(createElement(Data, { fileSizes: {} })));
  expect(host.querySelector('a[href="data/tableau_starter.zip"]')).toBeNull();
  expect(host.querySelector("#data-tableau")?.closest("section")?.textContent).toContain("not available in this build");
});
