import { createHash } from "node:crypto";
import { describe, expect, it } from "vitest";
import explanationText from "../../../models/lightgbm_release_20261205_explanations.json?raw";
import recordText from "../../../models/lightgbm_release_20261205_review.json?raw";
import { contributionUnit, explanationFor, signedContribution, type RecordedForecast } from "./forecastDrivers";

const data = JSON.parse(explanationText);
const record = JSON.parse(recordText);
const point: RecordedForecast = record.forecasts.find((row: RecordedForecast) => row.target === "cpi");
const lookup = (value: unknown = data, forecast = point) =>
  explanationFor(value, forecast, data.source_record, record.created_at_utc);

describe("recorded LightGBM drivers", () => {
  it("binds all three additive explanations to the exact saved record", () => {
    expect(createHash("sha256").update(recordText.replace(/\r\n/g, "\n")).digest("hex")).toBe(data.source_record_sha256);
    for (const forecast of record.forecasts as RecordedForecast[]) {
      const row = lookup(data, forecast)!;
      expect(row).not.toBeNull();
      expect(row.base_value + row.features.reduce((sum, f) => sum + f.contribution, 0)).toBeCloseTo(forecast.value, 9);
    }
  });

  it("withholds explanations attached to another run, target period, unit or point", () => {
    expect(explanationFor(data, point, "another.json", record.created_at_utc)).toBeNull();
    expect(explanationFor(data, point, data.source_record, "2026-12-06T00:00:00Z")).toBeNull();
    expect(lookup(data, { ...point, period: "2026-12-01" })).toBeNull();
    expect(lookup(data, { ...point, unit: "thousands of jobs" })).toBeNull();
    expect(lookup(data, { ...point, value: point.value + .01 })).toBeNull();
    expect(lookup(data, { ...point, value: NaN })).toBeNull();
  });

  it("rejects non-additive, duplicate and non-finite contributions", () => {
    for (const mutate of [
      (r: typeof data) => { r.forecasts[1].base_value += .01; },
      (r: typeof data) => { r.forecasts[1].features[0].contribution = Infinity; },
      (r: typeof data) => { r.forecasts[1].features[0].input_value = NaN; },
      (r: typeof data) => { r.forecasts[1].features[1].feature = r.forecasts[1].features[0].feature; },
      (r: typeof data) => { r.forecasts.push(r.forecasts[1]); },
    ]) {
      const altered = structuredClone(data);
      mutate(altered);
      expect(lookup(altered)).toBeNull();
    }
    expect(lookup(null)).toBeNull();
  });

  it("retains missing inputs, contribution signs and target-specific units", () => {
    const payroll = record.forecasts.find((row: RecordedForecast) => row.target === "payrolls");
    const housing = lookup(data, payroll)!.features.find((f) => f.feature === "HOUST")!;
    expect(housing.input_value).toBeNull();
    expect(housing.contribution).not.toBe(0);
    expect(contributionUnit("payrolls")).toBe("thousand jobs");
    expect(contributionUnit("cpi")).toContain("m/m");
    expect(contributionUnit("gdp")).toContain("annualized q/q");
    expect(signedContribution(.000001)).toBe("+<0.0001");
    expect(signedContribution(-.000001)).toBe("-<0.0001");
    expect(signedContribution(0)).toBe("0.0000");
  });
});
