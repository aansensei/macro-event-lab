// @vitest-environment happy-dom
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, expect, it, vi } from "vitest";

import { readThemePref } from "./theme";

const page = readFileSync(join(process.cwd(), "index.html"), "utf8");
const script = page.slice(page.indexOf("<script>") + "<script>".length, page.indexOf("</script>"));

function firstPaint(stored: string | null, deviceIsDark: boolean): [string | null, string | null] {
  const root = document.documentElement;
  const storage = { getItem: () => stored };
  const view = { matchMedia: () => ({ matches: deviceIsDark }) };
  new Function("window", "localStorage", "document", script)(view, storage, document);
  return [root.getAttribute("data-theme"), root.getAttribute("data-theme-pref")];
}

afterEach(() => {
  vi.restoreAllMocks();
  document.documentElement.removeAttribute("data-theme");
  document.documentElement.removeAttribute("data-theme-pref");
});

it("paints light on a first visit, even on a dark device", () => {
  expect(firstPaint(null, true)).toEqual(["light", "light"]);
  expect(firstPaint(null, false)).toEqual(["light", "light"]);
});

it("keeps what the visitor chose", () => {
  expect(firstPaint("dark", false)).toEqual(["dark", "dark"]);
  expect(firstPaint("light", true)).toEqual(["light", "light"]);
  expect(firstPaint("system", true)).toEqual(["dark", "system"]);
  expect(firstPaint("system", false)).toEqual(["light", "system"]);
});

it("treats an unknown stored value as light", () => {
  expect(firstPaint("purple", true)).toEqual(["light", "light"]);
});

it("reads light when the page carries no choice", () => {
  expect(readThemePref()).toBe("light");
  document.documentElement.setAttribute("data-theme-pref", "system");
  expect(readThemePref()).toBe("system");
});
