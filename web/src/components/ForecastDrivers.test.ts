// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it } from "vitest";
import recordText from "../../../models/lightgbm_release_20261205_review.json?raw";
import { ForecastDrivers } from "./ForecastDrivers";
import { TrainingSnapshot } from "./TrainingSnapshot";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
const record = JSON.parse(recordText);
const props = { forecasts: record.forecasts, record: "lightgbm_release_20261205_review.json", recordedAt: record.created_at_utc };

it("switches between the three forecast decompositions and exposes missing inputs", async () => {
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => root.render(createElement(ForecastDrivers, props)));
    expect(host.textContent).toContain("What moved this forecast?");
    expect(host.textContent).toContain("0.1360");
    expect(host.querySelectorAll(".drivers-list li")).toHaveLength(9);
    expect(host.textContent).toContain("do not measure economic causes");
    const buttons = [...host.querySelectorAll("button")];
    await act(async () => buttons.find((b) => b.textContent === "Payrolls")!.click());
    expect(buttons.find((b) => b.textContent === "Payrolls")!.getAttribute("aria-pressed")).toBe("true");
    expect(host.querySelectorAll(".drivers-list li")).toHaveLength(8);
    expect(host.textContent).toContain("64.2773");
    expect(host.textContent).toContain("-54.7235");
    expect(host.textContent).toContain("Housing starts (missing input)");
    expect(host.querySelector("details summary")!.textContent).toContain("inputs and their units");
    expect(host.querySelector("details")!.textContent).toContain("Missing");
    await act(async () => buttons.find((b) => b.textContent === "GDP growth")!.click());
    expect(host.querySelectorAll(".drivers-list li")).toHaveLength(7);
    expect(host.textContent).toContain("2.6515");
    expect(host.textContent).toContain("annualized q/q");
    for (const link of host.querySelectorAll("a")) expect(link.rel).toContain("noopener");
  } finally { await act(async () => root.unmount()); }
});

it("withholds an unavailable explanation without showing a misleading chart", async () => {
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => root.render(createElement(ForecastDrivers, { ...props, data: null })));
    expect(host.querySelector('[role="status"]')?.textContent).toContain("Explanation unavailable");
    expect(host.querySelectorAll(".drivers-list li")).toHaveLength(0);
  } finally { await act(async () => root.unmount()); }
});

it("does not attach the retrospective explanation to the original run", async () => {
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => root.render(createElement(TrainingSnapshot)));
    expect(host.querySelector(".forecast-drivers")).not.toBeNull();
    const original = [...host.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Original run"))!;
    await act(async () => original.click());
    expect(host.querySelector(".forecast-drivers")).toBeNull();
    expect(host.textContent).toContain("0.14");
  } finally { await act(async () => root.unmount()); }
});
