import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { expect, it } from "vitest";

const source = join(process.cwd(), "src");
const sheets = ["contents.css", "header.css"].map((name) => readFileSync(join(source, "styles", name), "utf8")).join("\n");

it("styles every sheet class that the menu and the contents sheet use", () => {
  const used = new Set<string>();
  for (const name of ["MobileMenu.tsx", "SectionRail.tsx"]) {
    const code = readFileSync(join(source, "components", name), "utf8");
    for (const match of code.matchAll(/className="([^"]+)"/g)) {
      for (const item of match[1]!.split(" ")) if (/^contents-/.test(item)) used.add(item);
    }
  }
  expect(readdirSync(join(source, "styles"))).toContain("contents.css");
  expect(used.has("contents-close")).toBe(true);
  for (const item of used) expect(sheets, item).toMatch(new RegExp(`\\.${item}(?![a-z-])`));
});

it("puts the menu title and its close button at the two ends of one row", () => {
  expect(sheets).toMatch(/\.contents-head \{[^}]*justify-content: space-between/);
  expect(sheets).toMatch(/\.contents-close \{[^}]*width: 44px; height: 44px/);
});
