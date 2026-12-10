import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";

import { PandemicNote } from "./PandemicNote";

const render = (target: string, period?: string) => renderToStaticMarkup(createElement(PandemicNote, { target, period }));

it("names the COVID shock only where the May 2020 payroll forecasts appear", () => {
  expect(render("payrolls")).toContain("COVID shock");
  expect(render("payrolls", "2020-05-01")).toContain("May 2020");
  expect(render("payrolls", "2020-04-01")).toBe("");
  expect(render("cpi")).toBe("");
});
