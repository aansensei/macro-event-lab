import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, it } from "vitest";

const read = (name: string) => readFileSync(join(process.cwd(), "src/styles", name), "utf8");
const rule = (css: string, selector: string) => {
  const start = css.indexOf(`\n${selector} {`);
  expect(start, selector).toBeGreaterThanOrEqual(0);
  return css.slice(start, css.indexOf("}", start));
};

it("sets guides, invites and notes with rules instead of filled boxes with an accent edge", () => {
  const cases: [string, string[]][] = [
    ["components/page-guide.css", [".page-guide > div"]],
    ["pages/arena.css", [".play-invite", ".track-waiting"]],
    ["pages/notes.css", [".notes-featured", ".note-card", ".note-about", ".notes-editorial-rule"]],
    ["pages/public-home.css", [".home-notes", ".public-note"]],
    ["pages/revisions.css", [".rev-note"]],
    ["pages/about.css", [".journal-entry"]],
  ];
  for (const [file, selectors] of cases) {
    const css = "\n" + read(file);
    for (const selector of selectors) {
      const body = rule(css, selector);
      expect(body, selector).not.toMatch(/border-radius|background-color: var\(--surface\)|background: var\(--surface\)/);
      expect(body, selector).not.toMatch(/border-left: [23]px/);
    }
  }
});

it("lifts no note or trouble entry into a shadowed box on hover", () => {
  expect(read("motion.css")).not.toMatch(/\.note-card|\.journal-trouble/);
});
