import snapshotText from "../../../models/lightgbm_release_20261205.json?raw";
import type { TargetId } from "../data/arena";
import { referenceLabel } from "../lib/monitoringWords";

interface Evaluation { target: TargetId; n: number; rmse: number; naive_rmse: number; unit: string }
interface Forecast {
  target: TargetId; label: string; unit: string; period: string; value: number;
  release_date: string | null;
}
export interface TrainingReport {
  created_at_utc: string; latest_source_vintage: string;
  evaluations: Evaluation[]; forecasts: Forecast[];
}
const saved: TrainingReport = JSON.parse(snapshotText);

export function TrainingSnapshot({ report = saved }: { report?: TrainingReport }) {
  return <section className="monitoring-section" aria-labelledby="training-snapshot">
    <p className="section-kicker">Dated experiment</p>
    <h2 id="training-snapshot" className="t-h3">LightGBM training and release forecasts</h2>
    <p>A fixed snapshot recorded <time dateTime={report.created_at_utc}>{report.created_at_utc}</time>.
      Latest source vintage: {report.latest_source_vintage}. These points stay fixed when the daily forecasts change.</p>
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Recorded LightGBM release forecasts">
      <table className="monitoring-table">
        <caption>Model forecasts from this run. Publication timestamps in the repository establish when they became public.</caption>
        <thead><tr><th scope="col">Target and period</th><th scope="col">Forecast</th><th scope="col">Unit</th><th scope="col">Release date</th></tr></thead>
        <tbody>{report.forecasts.map((row) => <tr key={row.target}>
          <th scope="row">{row.label}, {referenceLabel(row.period, row.target === "gdp")}</th>
          <td className="num">{row.value.toFixed(2)}</td><td>{row.unit}</td>
          <td>{row.release_date ?? "Schedule unconfirmed"}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <p>No 90% range is issued from this short run: the protocol needs 40 prior public errors.</p>
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Recent LightGBM replay versus naive">
      <table className="monitoring-table">
        <caption>Recent historical replay, with an independent fit at every origin. Lower RMSE is closer. Each baseline uses the same periods as the model.</caption>
        <thead><tr><th scope="col">Target</th><th scope="col">Origins</th><th scope="col">Tree RMSE</th><th scope="col">Naive RMSE</th><th scope="col">Unit</th></tr></thead>
        <tbody>{report.evaluations.map((row) => <tr key={row.target}>
          <th scope="row">{row.target.toUpperCase()}</th><td className="num">{row.n}</td>
          <td className="num">{row.rmse.toFixed(3)}</td><td className="num">{row.naive_rmse.toFixed(3)}</td><td>{row.unit}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <p>The L2 penalty is selected inside each training window. This descriptive replay is a small sample, not an untouched holdout. GDP error is higher than its baseline in this run. Differences here do not establish superiority.</p>
    <p><a href="https://github.com/aansensei/macro-event-lab/blob/main/models/lightgbm_release_20261205.json" target="_blank" rel="noopener noreferrer">Read the full training record, input hashes and points</a></p>
  </section>;
}
