import type { TargetId } from "./arena";
import { arrayValue, countValue, dateValue, fetchPublicJson, objectValue, textValue, uniqueValues } from "./publicData";

export interface ErrorWindow {
  start: string; end: string; n: number; rmse: number; mae: number; naive_rmse: number | null; naive_mae: number | null;
}
export interface CoverageWindow {
  start: string; end: string; n: number; coverage_90: number; coverage_90_lo: number; coverage_90_hi: number;
  mean_width: number; flagged: boolean;
}
export interface MonitoringSeries {
  target: TargetId; contestant: string; window: number; errors: ErrorWindow[]; coverage: CoverageWindow[];
}
export interface MethodScores {
  coverage: number; coverage_lo: number; coverage_hi: number; mean_width: number;
  pinball_05: number; pinball_50: number; pinball_95: number;
}
export interface IntervalRow {
  target: TargetId; scope: "all" | "ex2020"; n: number; crossings: number; conformal: MethodScores; quantile: MethodScores;
}
export interface Change {
  n: number; rmse_full: number; rmse_change: number; mae_full: number; mae_change: number;
  largest_period: string | null; largest_share: number | null;
}
export interface AblationRow {
  target: TargetId; model: "ridge" | "lasso"; group: string; removed: string[]; all: Change; ex2020: Change | null;
}
export type StudyStatus = "ready" | "not_run" | "inputs_changed";
export interface Study<Row> { status: StudyStatus; created_at_utc: string | null; rows: Row[] }
export interface Monitoring {
  schema_version: 1; information_date: string; level: number; series: MonitoringSeries[];
  studies: { intervals: Study<IntervalRow>; ablation: Study<AblationRow> };
}

export const MONITORING_NOT_BUILT = "The monitoring file has not been published yet. It appears after the next full data build.";

function targetId(value: unknown): TargetId {
  if (value !== "gdp" && value !== "cpi" && value !== "payrolls") throw new Error("Monitoring: unknown target.");
  return value;
}

function number(value: unknown, where: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) throw new Error(`${where}: expected a number.`);
  return value;
}

function share(value: unknown, where: string): number {
  const found = number(value, where);
  if (found < 0 || found > 1) throw new Error(`${where}: expected a share from 0 to 1.`);
  return found;
}

const optional = (value: unknown, where: string) => (value === null ? null : number(value, where));

function errorWindow(raw: unknown): ErrorWindow {
  const row = objectValue(raw, "Error window");
  return {
    start: dateValue(row.start, "Window start"), end: dateValue(row.end, "Window end"), n: countValue(row.n, "Window size"),
    rmse: number(row.rmse, "RMSE"), mae: number(row.mae, "MAE"),
    naive_rmse: optional(row.naive_rmse, "Naive RMSE"), naive_mae: optional(row.naive_mae, "Naive MAE"),
  };
}

function coverageWindow(raw: unknown): CoverageWindow {
  const row = objectValue(raw, "Coverage window");
  if (typeof row.flagged !== "boolean") throw new Error("Coverage window: expected a flag.");
  return {
    start: dateValue(row.start, "Window start"), end: dateValue(row.end, "Window end"), n: countValue(row.n, "Window size"),
    coverage_90: share(row.coverage_90, "Coverage"), coverage_90_lo: share(row.coverage_90_lo, "Coverage low"),
    coverage_90_hi: share(row.coverage_90_hi, "Coverage high"), mean_width: number(row.mean_width, "Width"), flagged: row.flagged,
  };
}

function methodScores(raw: unknown): MethodScores {
  const row = objectValue(raw, "Interval method");
  return {
    coverage: share(row.coverage, "Coverage"), coverage_lo: share(row.coverage_lo, "Coverage low"),
    coverage_hi: share(row.coverage_hi, "Coverage high"), mean_width: number(row.mean_width, "Width"),
    pinball_05: number(row.pinball_05, "Pinball"), pinball_50: number(row.pinball_50, "Pinball"), pinball_95: number(row.pinball_95, "Pinball"),
  };
}

function intervalRow(raw: unknown): IntervalRow {
  const row = objectValue(raw, "Interval study row");
  if (row.scope !== "all" && row.scope !== "ex2020") throw new Error("Interval study: unknown scope.");
  return {
    target: targetId(row.target), scope: row.scope, n: countValue(row.n, "Origins"), crossings: countValue(row.crossings, "Crossings"),
    conformal: methodScores(row.conformal), quantile: methodScores(row.quantile),
  };
}

function change(raw: unknown): Change {
  const row = objectValue(raw, "Indicator study change");
  return {
    n: countValue(row.n, "Origins"), rmse_full: number(row.rmse_full, "RMSE"), rmse_change: number(row.rmse_change, "RMSE change"),
    mae_full: number(row.mae_full, "MAE"), mae_change: number(row.mae_change, "MAE change"),
    largest_period: row.largest_period === null ? null : dateValue(row.largest_period, "Largest period"),
    largest_share: row.largest_share === null ? null : share(row.largest_share, "Largest share"),
  };
}

function ablationRow(raw: unknown): AblationRow {
  const row = objectValue(raw, "Indicator study row");
  if (row.model !== "ridge" && row.model !== "lasso") throw new Error("Indicator study: unknown model.");
  return {
    target: targetId(row.target), model: row.model, group: textValue(row.group, "Group"),
    removed: arrayValue(row.removed, "Removed indicators").map((name) => textValue(name, "Indicator")),
    all: change(row.all), ex2020: row.ex2020 === null ? null : change(row.ex2020),
  };
}

function study<Row>(raw: unknown, parse: (value: unknown) => Row): Study<Row> {
  const found = objectValue(raw, "Study");
  if (found.status !== "ready" && found.status !== "not_run" && found.status !== "inputs_changed") throw new Error("Study: unknown status.");
  return {
    status: found.status,
    created_at_utc: found.created_at_utc === null ? null : textValue(found.created_at_utc, "Study time"),
    rows: arrayValue(found.rows, "Study rows").map(parse),
  };
}

export function parseMonitoring(value: unknown): Monitoring {
  const root = objectValue(value, "Monitoring");
  if (root.schema_version !== 1) throw new Error("Unsupported monitoring data version.");
  const series = arrayValue(root.series, "Monitoring series").map((raw): MonitoringSeries => {
    const row = objectValue(raw, "Series");
    return {
      target: targetId(row.target), contestant: textValue(row.contestant, "Contestant"), window: countValue(row.window, "Window"),
      errors: arrayValue(row.errors, "Error windows").map(errorWindow),
      coverage: arrayValue(row.coverage, "Coverage windows").map(coverageWindow),
    };
  });
  uniqueValues(series.map((row) => `${row.target}:${row.contestant}`), "Monitoring series");
  const studies = objectValue(root.studies, "Studies");
  return {
    schema_version: 1, information_date: dateValue(root.information_date, "Information date"), level: share(root.level, "Level"),
    series, studies: { intervals: study(studies.intervals, intervalRow), ablation: study(studies.ablation, ablationRow) },
  };
}

export async function loadMonitoring(fetchImpl: typeof fetch = fetch): Promise<Monitoring> {
  return parseMonitoring(await fetchPublicJson("monitoring", MONITORING_NOT_BUILT, fetchImpl));
}
