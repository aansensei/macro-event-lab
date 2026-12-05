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
  expect(host.querySelector('a[href$="lightgbm_release_20261205_review.json"]')).not.toBeNull();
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

async function renderReport(report: TrainingReport, check: (host: HTMLDivElement, text: string) => void) {
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => root.render(createElement(TrainingSnapshot, { report })));
  try {
    check(host, host.textContent ?? "");
  } finally {
    await act(async () => root.unmount());
  }
}

function makeReport(forecasts: TrainingReport["forecasts"]): TrainingReport {
  return {
    created_at_utc: "2026-12-05T04:00:00Z",
    latest_source_vintage: "2026-12-04",
    forecasts,
    evaluations: [{ target: "cpi", unit: "percent m/m", n: 40, rmse: 0.23, naive_rmse: 0.27 }],
  };
}

it("withholds the range column when calibration_n is below 40", async () => {
  await renderReport(
    makeReport([
      {
        target: "cpi", label: "Inflation", unit: "percent m/m", period: "2026-11-01",
        value: 0.2, release_date: "2026-12-10", lo: -0.1, hi: 0.5, calibration_n: 39, interval_level: 0.9,
      },
    ]),
    (host, text) => {
      const headers = Array.from(host.querySelectorAll("th")).map((cell) => cell.textContent);
      expect(headers).not.toContain("90% range");
      expect(text).toContain("0.20");
      expect(text).toContain("No 90% range is issued");
      expect(text).not.toContain("-0.10 to 0.50");
      expect(text).not.toContain("Actual coverage can differ");
    },
  );
});

it("withholds the range column when interval_level is not 0.9", async () => {
  await renderReport(
    makeReport([
      {
        target: "cpi", label: "Inflation", unit: "percent m/m", period: "2026-11-01",
        value: 0.2, release_date: "2026-12-10", lo: -0.1, hi: 0.5, calibration_n: 40, interval_level: 0.8,
      },
      {
        target: "gdp", label: "GDP growth", unit: "annualized percent q/q", period: "2026-10-01",
        value: 2.0, release_date: "2027-01-28", lo: 0.5, hi: 3.5, calibration_n: 40, interval_level: 0.95,
      },
    ]),
    (host, text) => {
      const headers = Array.from(host.querySelectorAll("th")).map((cell) => cell.textContent);
      expect(headers).not.toContain("90% range");
      expect(text).toContain("0.20");
      expect(text).toContain("2.00");
      expect(text).toContain("No 90% range is issued");
      expect(text).not.toContain("-0.10 to 0.50");
      expect(text).not.toContain("0.50 to 3.50");
    },
  );
});

it("withholds ranges with NaN, infinite bounds, or non-finite point forecasts", async () => {
  await renderReport(
    makeReport([
      {
        target: "cpi", label: "Inflation", unit: "percent m/m", period: "2026-11-01",
        value: 0.2, release_date: "2026-12-10", lo: Number.NaN, hi: 0.5, calibration_n: 40, interval_level: 0.9,
      },
      {
        target: "gdp", label: "GDP growth", unit: "annualized percent q/q", period: "2026-10-01",
        value: 2.0, release_date: "2027-01-28", lo: -Infinity, hi: 3.5, calibration_n: 40, interval_level: 0.9,
      },
      {
        target: "payrolls", label: "Payrolls", unit: "thousands of jobs", period: "2026-12-01",
        value: Number.POSITIVE_INFINITY, release_date: "2027-01-08", lo: 10, hi: 100, calibration_n: 40, interval_level: 0.9,
      },
    ]),
    (host, text) => {
      const headers = Array.from(host.querySelectorAll("th")).map((cell) => cell.textContent);
      expect(headers).not.toContain("90% range");
      expect(text).toContain("0.20");
      expect(text).toContain("2.00");
      expect(text).toContain("No 90% range is issued");
      expect(text).not.toContain("10.00 to 100.00");
    },
  );
});

it("withholds ranges when bounds are inverted or exclude the point forecast", async () => {
  await renderReport(
    makeReport([
      {
        target: "cpi", label: "Inflation", unit: "percent m/m", period: "2026-11-01",
        value: 0.2, release_date: "2026-12-10", lo: 0.5, hi: -0.1, calibration_n: 40, interval_level: 0.9,
      },
      {
        target: "gdp", label: "GDP growth", unit: "annualized percent q/q", period: "2026-10-01",
        value: 2.0, release_date: "2027-01-28", lo: 2.5, hi: 4.0, calibration_n: 40, interval_level: 0.9,
      },
    ]),
    (host, text) => {
      const headers = Array.from(host.querySelectorAll("th")).map((cell) => cell.textContent);
      expect(headers).not.toContain("90% range");
      expect(text).toContain("0.20");
      expect(text).toContain("2.00");
      expect(text).toContain("No 90% range is issued");
      expect(text).not.toContain("0.50 to -0.10");
      expect(text).not.toContain("2.50 to 4.00");
    },
  );
});

it("renders a mixed table showing only the valid range and withholding invalid rows", async () => {
  await renderReport(
    makeReport([
      {
        target: "cpi", label: "Inflation", unit: "percent m/m", period: "2026-11-01",
        value: 0.2, release_date: "2026-12-10", lo: -0.1, hi: 0.5, calibration_n: 40, interval_level: 0.9,
      },
      {
        target: "gdp", label: "GDP growth", unit: "annualized percent q/q", period: "2026-10-01",
        value: 2.0, release_date: "2027-01-28", lo: 1.0, hi: 3.0, calibration_n: 39, interval_level: 0.9,
      },
      {
        target: "payrolls", label: "Payrolls", unit: "thousands of jobs", period: "2026-12-01",
        value: 65.0, release_date: "2027-01-08", lo: 90.0, hi: 40.0, calibration_n: 40, interval_level: 0.9,
      },
    ]),
    (host, text) => {
      const headers = Array.from(host.querySelectorAll("th")).map((cell) => cell.textContent);
      expect(headers).toContain("90% range");
      expect(text).toContain("-0.10 to 0.50");
      expect(text.match(/Not issued/g)).toHaveLength(2);
      expect(text).toContain("0.20");
      expect(text).toContain("2.00");
      expect(text).toContain("65.00");
      expect(text).not.toContain("1.00 to 3.00");
      expect(text).not.toContain("90.00 to 40.00");
      expect(text).toContain("Actual coverage can differ");
    },
  );
});
