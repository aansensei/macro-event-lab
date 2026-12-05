// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it } from "vitest";

import { TrainingSnapshot, type TrainingReport } from "./TrainingSnapshot";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

it("shows the fixed forecast date, all units, unconfirmed schedules and the losing GDP replay", async () => {
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => root.render(createElement(TrainingSnapshot)));
  const original = Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.startsWith("Original run"))!;
  await act(async () => original.click());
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

it("starts with the reviewed run and preserves the recent GDP limitation", async () => {
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => root.render(createElement(TrainingSnapshot)));
  const text = host.textContent ?? "";
  expect(text).toContain("90% conformal ranges");
  expect(text).toContain("2027-01-28");
  expect(text).toContain("2027-01-08");
  expect(text).toContain("1.970 / 1.665");
  expect(text).toContain("40-origin GDP window includes 2020");
  expect(text).toContain("original first forecast in the ledger remains");
  expect(host.querySelector("a")?.href).toContain("lightgbm_release_20261205_review.json");
  await act(async () => root.unmount());
});

it("shows ranges and cutoff checks only when the supplied run contains them", async () => {
  const report: TrainingReport = {
    created_at_utc: "2026-12-05T04:00:00Z", latest_source_vintage: "2026-12-04",
    availability: { cutoff_utc: "2026-12-05T03:59:00Z", withheld_observation_rows: 2, withheld_survey_rows: 1 },
    forecasts: [
      { target: "cpi", label: "Inflation", unit: "percent m/m", period: "2026-11-01", value: .2,
        release_date: "2026-12-10", lo: -.1, hi: .5, calibration_n: 40, interval_level: .9 },
      { target: "gdp", label: "GDP growth", unit: "annualized percent q/q", period: "2026-10-01", value: 2,
        release_date: null },
    ],
    evaluations: [{ target: "cpi", unit: "percent m/m", n: 40, rmse: null, naive_rmse: null }],
  };
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => root.render(createElement(TrainingSnapshot, { report })));
  const text = host.textContent ?? "";
  expect(text).toContain("-0.10 to 0.50");
  expect(text).toContain("Not issued");
  expect(text).toContain("2 later observations and 1 later survey rows withheld");
  expect(text).toContain("Actual coverage can differ");
  expect(text).toContain("Not available");
  expect(text).not.toContain("No 90% range is issued");
  expect(text).not.toContain("GDP error is higher");
  await act(async () => root.unmount());
});
