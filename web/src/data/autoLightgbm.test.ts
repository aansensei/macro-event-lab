// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import explanationText from "../../../models/lightgbm_release_20261205_explanations.json?raw";
import { AutomaticLightGBM } from "../components/AutomaticLightGBM";
import { parseAutoLightgbm } from "./autoLightgbm";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
afterEach(() => vi.unstubAllGlobals());

function fixture() {
  const explanation = JSON.parse(explanationText);
  const cpi = explanation.forecasts.find((f: { target: string }) => f.target === "cpi");
  return { schema_version: 1, checked_at_utc: "2026-12-06T14:35:00Z", states:
    ["gdp", "cpi", "payrolls"].map((target) => ({ target, status: "preserved", reason: "Existing point preserved." })),
  records: [{ ...explanation, source_record: `models/auto_lightgbm/cpi_${cpi.period}.json`,
    source_record_sha256: "a".repeat(64),
    forecasts: [{ ...cpi, release_date: "2026-12-10", lo: null, hi: null, interval_level: null, calibration_n: 0 }] }] };
}

it("accepts a signed saved-model explanation and a withheld range", () => {
  const parsed = parseAutoLightgbm(fixture());
  expect(parsed.records[0]?.forecasts[0].value).toBeCloseTo(.1360160773, 9);
  expect(parsed.records[0]?.forecasts[0].lo).toBeNull();
});

it.each(["point", "contribution", "path", "range", "recorded", "duplicate"])("rejects a mismatched %s", (field) => {
  const data = fixture();
  const record = data.records[0]!;
  if (field === "point") record.forecasts[0]!.value += 1;
  if (field === "contribution") record.forecasts[0]!.features[0].contribution += 1;
  if (field === "path") record.source_record = "../../outside.json";
  if (field === "range") Object.assign(record.forecasts[0]!, { lo: -1, hi: 1, calibration_n: 12, interval_level: .9 });
  if (field === "recorded") record.source_record_created_at_utc = "2026-12-11T00:00:00Z";
  if (field === "duplicate") data.records.push(record);
  expect(() => parseAutoLightgbm(data)).toThrow();
});

it("renders saved contributions and keeps an empty target honest", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(fixture()), { status: 200 })));
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  try {
    await act(async () => root.render(createElement(AutomaticLightGBM)));
    expect(host.textContent).toContain("0.1360");
    expect(host.textContent).toContain("same fitted trees as the forecast");
    expect(host.textContent).not.toContain("original fitted trees were not saved");
    expect(host.textContent).toContain("0 of 40 required earlier errors");
    expect(host.querySelector<HTMLAnchorElement>('a[href*="auto_lightgbm/cpi_"]')?.href).toMatch(/github.com\/aansensei/);
    const buttons = [...host.querySelectorAll("button")];
    await act(async () => buttons.find((b) => b.textContent === "Payrolls")!.click());
    expect(host.textContent).toContain("No model has been issued by the automatic cycle");
    expect(host.querySelector(".forecast-drivers")).toBeNull();
  } finally { await act(async () => root.unmount()); host.remove(); }
});

it("displays an unavailable check without implying that training ran", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("", { status: 404 })));
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => root.render(createElement(AutomaticLightGBM)));
    expect(host.textContent).toContain("first automatic LightGBM check has not been published");
    expect(host.querySelector(".forecast-drivers")).toBeNull();
  } finally { await act(async () => root.unmount()); }
});
