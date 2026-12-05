// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it } from "vitest";

import { TrainingSnapshot } from "./TrainingSnapshot";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

it("shows the fixed forecast date, all units, unconfirmed schedules and the losing GDP replay", async () => {
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => root.render(createElement(TrainingSnapshot)));
  const text = host.textContent ?? "";
  expect(text).toContain("0.14");
  expect(text).toContain("2.65");
  expect(text).toContain("64.28");
  expect(text).toContain("2026-12-10");
  expect(text.match(/Schedule unconfirmed/g)).toHaveLength(2);
  expect(text).toContain("GDP error is higher than its baseline");
  expect(text).toContain("not an untouched holdout");
  expect(text).toContain("40 prior public errors");
  expect(text).toContain("1.970");
  expect(text).toContain("1.665");
  const link = host.querySelector("a")!;
  expect(link.target).toBe("_blank");
  expect(link.rel).toContain("noopener");
  expect(host.querySelector("time")?.dateTime).toMatch(/^2026-12-05T/);
  await act(async () => root.unmount());
});
