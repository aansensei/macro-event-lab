import { readFileSync } from "node:fs";
import { join } from "node:path";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";

import { DataLineage } from "./DataLineage";

const html = renderToStaticMarkup(createElement(DataLineage));
const source = readFileSync(join(process.cwd(), "src/components/DataLineage.tsx"), "utf8");

it("gives every table a layer tag, a name and what it holds, joined by connectors", () => {
  const count = (name: string) => html.split(`class="${name}"`).length - 1;
  expect(count("lineage-name")).toBe(count("lineage-holds"));
  expect(count("lineage-name")).toBeGreaterThan(2);
  expect(count("lineage-method")).toBeGreaterThan(1);
});

it("lists the arena and the survey in the public pipeline, with one table in focus", () => {
  const publicStages = source.slice(source.indexOf("PUBLIC_EDITION ? ["), source.indexOf("] : ["));
  for (const name of ["alfred_observations", "spf_forecasts", "release_calendar", "arena", "revisions", "gdp_nowcast"]) {
    expect(publicStages).toContain(`name: "${name}"`);
  }
  expect(publicStages.match(/focal: true/g)).toHaveLength(1);
  expect(publicStages).not.toMatch(/kalshi/i);
});
