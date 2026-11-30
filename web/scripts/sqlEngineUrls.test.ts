import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, it } from "vitest";

import { tableUrl } from "../sql/setup";

const engine = readFileSync(join(process.cwd(), "sql/engine.ts"), "utf8");

it("asks for each table in the data folder of the site, under a repository path as well as at the root", () => {
  for (const name of ["arena_scores", "arena_forecasts", "revisions"]) {
    expect(tableUrl(name, "https://example.test/macro-event-lab/sql/engine.js").href).toBe(`https://example.test/macro-event-lab/data/${name}.csv`);
    expect(tableUrl(name, "https://example.test/sql/engine.js").href).toBe(`https://example.test/data/${name}.csv`);
  }
});

it("keeps templated paths away from import.meta.url, which the bundler would turn into an empty lookup", () => {
  expect(engine).not.toMatch(/new URL\(\s*`[^`]*\$\{[^`]*`\s*,\s*import\.meta\.url/);
  expect(engine).toContain("tableUrl(name, import.meta.url)");
});
