import { readFileSync } from "node:fs";
import { expect, it } from "vitest";

import { ALL_OPEN_DATA_FILES } from "./openData";

it.each([
  ["arena_forecasts.csv", "open_data.py", "FORECAST_HEADER"],
  ["arena_scores.csv", "open_data.py", "SCORE_HEADER"],
  ["revisions.csv", "open_data.py", "REVISIONS_HEADER"],
  ["monitoring.csv", "monitoring.py", "CSV_COLUMNS"],
])("documents every exported column of %s in pipeline order", (file, module, constant) => {
  const source = readFileSync(new URL(`../../../pipeline/src/macro_event_lab/${module}`, import.meta.url), "utf8");
  const block = source.match(new RegExp(`^${constant} = [\\[(]([\\s\\S]*?)[\\])]`, "m"));
  expect(block, `Missing pipeline header ${constant}`).not.toBeNull();
  const header = Array.from((block?.[1] ?? "").matchAll(/"([^"]+)"/g), (match) => match[1]);
  expect(header.length).toBeGreaterThan(0);
  const dictionary = ALL_OPEN_DATA_FILES.find((entry) => entry.file === file);
  expect(dictionary?.columns.map((column) => column.name)).toEqual(header);
});
