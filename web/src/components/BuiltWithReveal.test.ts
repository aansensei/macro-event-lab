// @vitest-environment happy-dom
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { BuiltWith } from "./BuiltWith";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
let host: HTMLDivElement;
let root: Root;
let reduced: boolean;
let media: EventTarget & { readonly matches: boolean };

beforeEach(() => {
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  reduced = false;
  media = Object.assign(new EventTarget(), { get matches() { return reduced; } });
  Object.defineProperty(media, "matches", { get: () => reduced });
  vi.stubGlobal("matchMedia", () => media);
  vi.stubGlobal("IntersectionObserver", class {
    observe() {}
    unobserve() {}
    disconnect() {}
  });
});

afterEach(async () => {
  await act(async () => root.unmount());
  host.remove();
  vi.unstubAllGlobals();
});

it("keeps built-with cards visible when reduced motion is active or turned on", async () => {
  reduced = true;
  await act(async () => root.render(createElement(BuiltWith)));
  expect(host.querySelector(".built-with")?.classList.contains("is-armed")).toBe(false);

  reduced = false;
  await act(async () => media.dispatchEvent(new Event("change")));
  expect(host.querySelector(".built-with")?.classList.contains("is-armed")).toBe(true);

  reduced = true;
  await act(async () => media.dispatchEvent(new Event("change")));
  expect(host.querySelector(".built-with")?.classList.contains("is-armed")).toBe(false);
});

it("marks built-with cards visible before printing", async () => {
  await act(async () => root.render(createElement(BuiltWith)));
  await act(async () => window.dispatchEvent(new Event("beforeprint")));
  const cards = Array.from(host.querySelectorAll(".built-card"));
  expect(cards).toHaveLength(4);
  expect(cards.every((card) => card.classList.contains("is-in"))).toBe(true);
});

it("keeps SQL dropdown above editor, mobile term hints inside viewport, and print reveals immediate", () => {
  const stylesDir = join(process.cwd(), "src", "styles");
  const motion = readFileSync(join(stylesDir, "motion.css"), "utf8");
  const dataCss = readFileSync(join(stylesDir, "pages", "data.css"), "utf8");
  const reading = readFileSync(join(stylesDir, "reading.css"), "utf8");
  const aboutCss = readFileSync(join(stylesDir, "pages", "about.css"), "utf8");

  expect(motion).toContain("animation: detail-in");
  expect(motion).toContain("transition: none !important;");
  expect(dataCss).toMatch(/\.sql-toolbar\s*\{[^}]*position:\s*relative;[^}]*z-index:\s*2;/);
  expect(reading).toMatch(/@media\s*\(max-width:\s*639px\)[\s\S]*\.term:hover::after,\s*\.term:focus-visible::after/);
  expect(aboutCss).toMatch(/@media\s*\(prefers-reduced-motion:\s*reduce\),\s*print/);
});
