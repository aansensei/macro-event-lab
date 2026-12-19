import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { HomeNotes } from "./HomeNotes";

it("features the recorded payroll review and links recent economics writing without API data", () => {
  const html = renderToStaticMarkup(createElement(HomeNotes));
  expect(html).toContain("Econ Notes");
  expect(html).toContain("I expected hiring to slow");
  expect(html).toContain("payroll-review.jpg");
  expect(html).toContain('href="?page=notes"');
  expect(html).toContain("2026-12-04_payrolls_november_review");
  expect(html).toContain("2027-01-13_cpi_december");
  expect(html).toContain("2027-01-08_payrolls_december");
  expect(html).toContain("December 2026 consumer prices");
  expect(html).toContain("December 2026 nonfarm payrolls");
});

it("does not show a placeholder block when there are no notes", () => {
  expect(renderToStaticMarkup(createElement(HomeNotes, { notes: [] }))).toBe("");
});
