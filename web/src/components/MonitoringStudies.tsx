import type { TargetId } from "../data/arena";
import type { AblationRow, IntervalRow, MethodScores, Monitoring, Study } from "../data/monitoring";
import { contestantName, GROUP_NAMES, referenceLabel } from "../lib/monitoringWords";
import { signed } from "../lib/format";
import { HowToRead } from "./HowToRead";

const percent = (value: number) => `${(100 * value).toFixed(1)}%`;
const digits = (target: TargetId) => (target === "payrolls" ? 1 : 3);

function unavailable(study: Study<unknown>): string | null {
  if (study.status === "not_run") return "This study has not been run for this build.";
  if (study.status === "inputs_changed") return "The data behind this study has changed since it ran, so its results are not shown.";
  return null;
}

function IntervalTable({ rows, target }: { rows: IntervalRow[]; target: TargetId }) {
  const chosen = rows.filter((row) => row.target === target);
  if (chosen.length === 0) return <p>No comparison is available for this target.</p>;
  const places = digits(target);
  const measures: [string, (m: MethodScores) => string][] = [
    ["Share inside the range (aim 90%)", (m) => `${percent(m.coverage)} (${percent(m.coverage_lo)} to ${percent(m.coverage_hi)})`],
    ["Mean width of the range", (m) => m.mean_width.toFixed(places)],
    ["Pinball loss at 0.05", (m) => m.pinball_05.toFixed(places)],
    ["Pinball loss at 0.5", (m) => m.pinball_50.toFixed(places)],
    ["Pinball loss at 0.95", (m) => m.pinball_95.toFixed(places)],
  ];
  return <>{chosen.map((row) => <div key={row.scope} className="table-scroll" tabIndex={0} role="region"
    aria-label={`Interval comparison, ${row.scope === "all" ? "all origins" : "without 2020"}`}>
    <table className="monitoring-table">
      <caption>{row.scope === "all" ? "All origins" : "Without 2020"}: {row.n} forecasts. Quantiles crossed at {row.crossings}.</caption>
      <thead><tr><th scope="col">Measure</th><th scope="col">Conformal (published)</th><th scope="col">Quantile trees</th></tr></thead>
      <tbody>{measures.map(([name, read]) => <tr key={name}><th scope="row">{name}</th>
        <td className="num">{read(row.conformal)}</td><td className="num">{read(row.quantile)}</td></tr>)}</tbody>
    </table>
  </div>)}</>;
}

function AblationTable({ rows, target }: { rows: AblationRow[]; target: TargetId }) {
  const chosen = rows.filter((row) => row.target === target);
  if (chosen.length === 0) return <p>No indicator study is available for this target.</p>;
  const places = digits(target);
  return <div className="table-scroll" tabIndex={0} role="region" aria-label="Change in error when a group of indicators is removed">
    <table className="monitoring-table">
      <caption>Change in error without each group. A positive number means the error grew without it.</caption>
      <thead><tr><th scope="col">Model and removed group</th><th scope="col">Forecasts</th><th scope="col">RMSE change</th>
        <th scope="col">RMSE change without 2020</th><th scope="col">MAE change</th><th scope="col">Largest single period</th></tr></thead>
      <tbody>{chosen.map((row) => <tr key={`${row.model}-${row.group}`}>
        <th scope="row">{contestantName(row.model)}: {GROUP_NAMES[row.group] ?? row.group}</th>
        <td className="num">{row.all.n}</td>
        <td className="num">{signed(row.all.rmse_change, places)} on {row.all.rmse_full.toFixed(places)}</td>
        <td className="num">{row.ex2020 ? `${signed(row.ex2020.rmse_change, places)} on ${row.ex2020.rmse_full.toFixed(places)}` : "Not available"}</td>
        <td className="num">{signed(row.all.mae_change, places)}</td>
        <td className="num">{row.all.largest_period && row.all.largest_share !== null
          ? `${referenceLabel(row.all.largest_period, target === "gdp")}, ${percent(row.all.largest_share)} of the movement` : "None"}</td>
      </tr>)}</tbody>
    </table>
  </div>;
}

export function MonitoringStudies({ studies, target }: { studies: Monitoring["studies"]; target: TargetId }) {
  return <>
    <section className="monitoring-section" aria-labelledby="monitoring-intervals">
      <p className="section-kicker">Exploratory</p>
      <h2 id="monitoring-intervals" className="t-h3">Two ways to draw the range, LightGBM only</h2>
      <p>The published range comes from recent errors (conformal). The comparison fits trees straight to the 5th, 50th and 95th percentiles on the same public data. The published range stays the conformal one.</p>
      {unavailable(studies.intervals) ? <p className="state-banner">{unavailable(studies.intervals)}</p>
        : <IntervalTable rows={studies.intervals.rows} target={target} />}
      <HowToRead subject="table">
        <p>A good 90 percent range holds the first print about nine times in ten and is as narrow as it can be while doing so. Read coverage and width together. Pinball loss scores one percentile: smaller means it sat closer. The conformal middle value is an average forecast, not a median. The history had already been seen when this comparison was designed.</p>
      </HowToRead>
    </section>
    <section className="monitoring-section" aria-labelledby="monitoring-indicators">
      <p className="section-kicker">Exploratory</p>
      <h2 id="monitoring-indicators" className="t-h3">What happens without a group of indicators</h2>
      <p>Ridge and LASSO are fitted again at every forecast date with one group of indicators removed. No contestant changes because of this.</p>
      {unavailable(studies.ablation) ? <p className="state-banner">{unavailable(studies.ablation)}</p>
        : <AblationTable rows={studies.ablation.rows} target={target} />}
      <HowToRead subject="table">
        <p>A change near zero means the other indicators could stand in. When one period makes up most of the movement, the difference rests on that episode and says little about ordinary times. These indicators move together, so the table does not show what causes what.</p>
      </HowToRead>
    </section>
  </>;
}
