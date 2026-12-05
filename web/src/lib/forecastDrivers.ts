import type { TargetId } from "../data/arena";

export interface RecordedForecast {
  target: TargetId; period: string; value: number; unit: string;
}
export interface ForecastDriver {
  feature: string; label: string; contribution: number; input_value: number | null; transform: string;
}
export interface ExplainedForecast extends RecordedForecast {
  base_value: number; features: ForecastDriver[];
}

const object = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value);
const finite = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value);
const text = (value: unknown): value is string => typeof value === "string" && value.trim().length > 0;

// Withhold a mismatched or non-additive explanation rather than attaching it to a different forecast.
export function explanationFor(
  data: unknown, forecast: RecordedForecast, record: string, recordedAt: string,
): ExplainedForecast | null {
  if (!object(data) || data.schema_version !== 1 || data.model !== "lightgbm"
    || data.method !== "native_tree_shap" || data.source_record !== record
    || data.source_record_hash_rule !== "utf8_bytes_crlf_to_lf"
    || data.source_record_created_at_utc !== recordedAt || !Array.isArray(data.forecasts)) return null;
  const matches = data.forecasts.filter((row: unknown) => object(row) && row.target === forecast.target);
  if (matches.length !== 1) return null;
  const row: unknown = matches[0];
  if (!object(row) || row.period !== forecast.period || row.unit !== forecast.unit
    || !finite(forecast.value) || !finite(row.value) || Math.abs(row.value - forecast.value) > 1e-10
    || !finite(row.base_value) || !Array.isArray(row.features) || row.features.length === 0) return null;
  const seen = new Set<string>();
  const features: ForecastDriver[] = [];
  for (const feature of row.features as unknown[]) {
    if (!object(feature) || !text(feature.feature) || seen.has(feature.feature)
      || !text(feature.label) || !text(feature.transform) || !finite(feature.contribution)
      || !(feature.input_value === null || finite(feature.input_value))) return null;
    seen.add(feature.feature);
    features.push({ feature: feature.feature, label: feature.label, contribution: feature.contribution,
      input_value: feature.input_value, transform: feature.transform });
  }
  const reconstructed = features.reduce((sum, f) => sum + f.contribution, row.base_value);
  if (!finite(reconstructed) || Math.abs(reconstructed - row.value) > 1e-8) return null;
  return { ...forecast, base_value: row.base_value, features };
}

export function contributionUnit(target: TargetId): string {
  return target === "payrolls" ? "thousand jobs" : target === "gdp"
    ? "percentage points, annualized q/q" : "percentage points, m/m";
}

export function signedContribution(value: number): string {
  // Keep small signed effects visible without treating a rounded zero as an exact zero.
  if (value !== 0 && Math.abs(value) < 0.0001) return value > 0 ? "+<0.0001" : "-<0.0001";
  return `${value > 0 ? "+" : ""}${value.toFixed(4)}`;
}
