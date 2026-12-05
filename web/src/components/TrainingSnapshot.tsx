import { useState } from "react";
import snapshotText from "../../../models/lightgbm_release_20261205.json?raw";
import reviewedText from "../../../models/lightgbm_release_20261205_review.json?raw";
import type { TargetId } from "../data/arena";
import { referenceLabel } from "../lib/monitoringWords";
import { ForecastDrivers } from "./ForecastDrivers";

interface Evaluation {
  target: TargetId; n: number; rmse: number | null; naive_rmse: number | null; unit: string;
  recent_12?: { n: number; rmse: number | null; naive_rmse: number | null };
}
interface Forecast {
  target: TargetId; label: string; unit: string; period: string; value: number;
  release_date: string | null;
  lo?: number | null; hi?: number | null; calibration_n?: number; interval_level?: number | null;
}
export interface TrainingReport {
  created_at_utc: string; latest_source_vintage: string;
  evaluations: Evaluation[]; forecasts: Forecast[];
  availability?: { cutoff_utc: string; withheld_observation_rows: number; withheld_survey_rows: number };
}
const saved: TrainingReport = JSON.parse(snapshotText);
const reviewed: TrainingReport = JSON.parse(reviewedText);

function hasValidRange(row: Forecast): row is Forecast & { lo: number; hi: number } {
  return row.interval_level === 0.9
    && typeof row.calibration_n === "number"
    && Number.isFinite(row.calibration_n)
    && row.calibration_n >= 40
    && typeof row.lo === "number"
    && typeof row.hi === "number"
    && Number.isFinite(row.lo)
    && Number.isFinite(row.hi)
    && Number.isFinite(row.value)
    && row.lo <= row.value
    && row.value <= row.hi;
}

export function TrainingSnapshot({ report: supplied }: { report?: TrainingReport }) {
  const [showOriginal, setShowOriginal] = useState(false);
  const report = supplied ?? (showOriginal ? saved : reviewed);
  const recordPath = showOriginal ? "lightgbm_release_20261205.json" : "lightgbm_release_20261205_review.json";
  const hasRanges = report.forecasts.some(hasValidRange);
  const hasRecent = report.evaluations.some((row) => row.recent_12);
  const higherError = report.evaluations.filter((row) => row.rmse !== null && row.naive_rmse !== null && row.rmse > row.naive_rmse)
    .map((row) => row.target === "payrolls" ? "Payrolls" : row.target.toUpperCase());
  return <section className="monitoring-section" aria-labelledby="training-snapshot">
    <p className="section-kicker">Dated experiment</p>
    <h2 id="training-snapshot" className="t-h3">LightGBM training and release forecasts</h2>
    {!supplied && <div className="notes-filters" role="group" aria-label="Recorded training runs">
      <button type="button" className="notes-filter-chip" aria-pressed={!showOriginal} onClick={() => setShowOriginal(false)}>Reviewed run, 40 origins per target</button>
      <button type="button" className="notes-filter-chip" aria-pressed={showOriginal} onClick={() => setShowOriginal(true)}>Original run, 12 origins per target</button>
    </div>}
    <p>A fixed snapshot recorded <time dateTime={report.created_at_utc}>{report.created_at_utc}</time>.
      Latest source vintage: {report.latest_source_vintage}. These points stay fixed when the daily forecasts change.</p>
    {report.availability && <p className="muted">Inputs checked against the publication clock at {report.availability.cutoff_utc}.
      {" "}{report.availability.withheld_observation_rows} later observations and {report.availability.withheld_survey_rows} later survey rows withheld.</p>}
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Recorded LightGBM release forecasts">
      <table className="monitoring-table">
        <caption>Model forecasts from this run. Publication timestamps in the repository establish when they became public.</caption>
        <thead><tr><th scope="col">Target and period</th><th scope="col">Forecast</th><th scope="col">Unit</th><th scope="col">Release date</th>
          {hasRanges && <th scope="col">90% range</th>}</tr></thead>
        <tbody>{report.forecasts.map((row) => <tr key={row.target}>
          <th scope="row">{row.label}, {referenceLabel(row.period, row.target === "gdp")}</th>
          <td className="num">{row.value.toFixed(2)}</td><td>{row.unit}</td>
          <td>{row.release_date ?? "Schedule unconfirmed"}</td>
          {hasRanges && <td className="num">{hasValidRange(row)
            ? `${row.lo.toFixed(2)} to ${row.hi.toFixed(2)}` : "Not issued"}</td>}
        </tr>)}</tbody>
      </table>
    </div>
    {hasRanges ? <p>90% conformal ranges use the last 40 prior public errors. Actual coverage can differ when the economy changes.</p>
      : <p>No 90% range is issued for this view. Ranges need at least 40 prior public errors and valid bounds.</p>}
    {!supplied && !showOriginal && <ForecastDrivers forecasts={report.forecasts} record={recordPath} recordedAt={report.created_at_utc} />}
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Recent LightGBM replay versus naive">
      <table className="monitoring-table">
        <caption>Recent historical replay, with an independent fit at every origin. Lower RMSE is closer. Each baseline uses the same periods as the model.</caption>
        <thead><tr><th scope="col">Target</th><th scope="col">Origins</th><th scope="col">Tree RMSE</th><th scope="col">Naive RMSE</th>
          {hasRecent && <th scope="col">Latest 12, tree / naive RMSE</th>}<th scope="col">Unit</th></tr></thead>
        <tbody>{report.evaluations.map((row) => <tr key={row.target}>
          <th scope="row">{row.target.toUpperCase()}</th><td className="num">{row.n}</td>
          <td className="num">{row.rmse === null ? "Not available" : row.rmse.toFixed(3)}</td><td className="num">{row.naive_rmse === null ? "Not available" : row.naive_rmse.toFixed(3)}</td>
          {hasRecent && <td className="num">{row.recent_12?.rmse != null && row.recent_12?.naive_rmse != null
            ? `${row.recent_12.rmse.toFixed(3)} / ${row.recent_12.naive_rmse.toFixed(3)}` : "Not available"}</td>}<td>{row.unit}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <p>The L2 penalty is selected inside each training window. This descriptive replay is a small sample, not an untouched holdout.
      {higherError.length > 0 && ` ${higherError.join(", ")} error is higher than its baseline in this run.`} Differences here do not establish superiority.</p>
    {hasRecent && <p>The 40-origin GDP window includes 2020. GDP error is higher than the baseline over the latest 12 origins. The longer window's improvement does not establish performance in recent conditions.</p>}
    <p>The original first forecast in the ledger remains the scoring record. This dated review does not replace it.</p>
    <p><a href={`https://github.com/aansensei/macro-event-lab/blob/main/models/${recordPath}`} target="_blank" rel="noopener noreferrer">Read the full training record, input hashes and points</a></p>
  </section>;
}
