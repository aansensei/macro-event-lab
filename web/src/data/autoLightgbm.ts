import type { TargetId } from "./arena";
import { arrayValue, dateValue, fetchPublicJson, objectValue, textValue, uniqueValues } from "./publicData";
import { explanationFor, type RecordedForecast } from "../lib/forecastDrivers";

export interface AutoForecast extends RecordedForecast {
  release_date: string; lo: number | null; hi: number | null; calibration_n: number;
}
export interface AutoRecord {
  source_record: string; source_record_created_at_utc: string; forecasts: [AutoForecast];
}
export interface AutoLightgbm {
  checked_at_utc: string;
  states: { target: TargetId; status: "withheld" | "preserved" | "recorded"; reason: string; period?: string }[];
  records: AutoRecord[];
}
function targetId(raw: unknown): TargetId {
  if (raw !== "gdp" && raw !== "cpi" && raw !== "payrolls") throw new Error("Unknown automatic forecast target.");
  return raw;
}
function timestamp(raw: unknown): string {
  const value = textValue(raw, "automatic forecast timestamp");
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value) || !Number.isFinite(Date.parse(value))) {
    throw new Error("Invalid automatic forecast timestamp.");
  }
  return value;
}
export function parseAutoLightgbm(raw: unknown): AutoLightgbm {
  const data = objectValue(raw, "automatic forecasts");
  if (data.schema_version !== 1) throw new Error("Unsupported automatic forecast format.");
  const checked_at_utc = timestamp(data.checked_at_utc);
  const states: AutoLightgbm["states"] = arrayValue(data.states, "automatic forecast states").map((raw) => {
    const row = objectValue(raw, "automatic forecast state");
    const target = targetId(row.target);
    const status = row.status;
    if (status !== "withheld" && status !== "preserved" && status !== "recorded") throw new Error("Invalid automatic forecast state.");
    return { target, status, reason: textValue(row.reason, "automatic forecast reason"),
      ...(row.period === undefined ? {} : { period: dateValue(row.period, "automatic forecast period") }) };
  });
  uniqueValues(states.map((s) => s.target), "automatic forecast states");
  if (states.length !== 3) throw new Error("Automatic forecast states must cover all three targets.");
  const records = arrayValue(data.records, "automatic forecast records").map((raw) => {
    const record = objectValue(raw, "automatic forecast record");
    const source_record = textValue(record.source_record, "automatic model path");
    const recordedAt = timestamp(record.source_record_created_at_utc);
    if (!/^[a-f0-9]{64}$/.test(String(record.source_record_sha256))) throw new Error("Missing automatic model checksum.");
    if (recordedAt > checked_at_utc) throw new Error("Automatic model was recorded after the check.");
    const forecasts = arrayValue(record.forecasts, "automatic forecasts").map((raw) => {
      const row = objectValue(raw, "automatic forecast");
      const target = targetId(row.target);
      const period = dateValue(row.period, "automatic forecast period");
      const release_date = dateValue(row.release_date, "automatic forecast release");
      if (source_record !== `models/auto_lightgbm/${target}_${period}.json`
        || recordedAt.slice(0, 10) >= release_date || typeof row.value !== "number" || !Number.isFinite(row.value)
        || typeof row.calibration_n !== "number" || !Number.isSafeInteger(row.calibration_n) || row.calibration_n < 0 || row.calibration_n > 40) {
        throw new Error("Invalid automatic forecast record.");
      }
      const unit = textValue(row.unit, "automatic forecast unit");
      const forecast = { target, period, value: row.value, unit };
      if (!explanationFor(record, forecast, source_record, recordedAt)) throw new Error("Automatic explanation does not match its forecast.");
      const hasRange = row.lo !== null || row.hi !== null;
      if (hasRange && (typeof row.lo !== "number" || typeof row.hi !== "number"
        || !Number.isFinite(row.lo) || !Number.isFinite(row.hi) || row.lo > row.value || row.hi < row.value
        || row.calibration_n !== 40 || row.interval_level !== 0.9)) throw new Error("Invalid automatic forecast range.");
      return { ...forecast, release_date, lo: hasRange ? row.lo as number : null,
        hi: hasRange ? row.hi as number : null, calibration_n: row.calibration_n };
    });
    if (forecasts.length !== 1) throw new Error("Each automatic archive must explain one forecast.");
    // Keep the validated signed attribution fields for ForecastDrivers.
    return { ...record, source_record, source_record_created_at_utc: recordedAt, forecasts: [
      { ...objectValue((record.forecasts as unknown[])[0], "explained forecast"), ...forecasts[0] },
    ] } as AutoRecord;
  });
  uniqueValues(records.map((r) => r.source_record), "automatic model archives");
  return { checked_at_utc, states, records };
}
export async function loadAutoLightgbm(): Promise<AutoLightgbm> {
  return parseAutoLightgbm(await fetchPublicJson("auto_lightgbm",
    "The first automatic LightGBM check has not been published yet.", fetch));
}
