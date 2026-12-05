import { useId, useState } from "react";
import explanationText from "../../../models/lightgbm_release_20261205_explanations.json?raw";
import type { TargetId } from "../data/arena";
import { contributionUnit, explanationFor, signedContribution, type RecordedForecast } from "../lib/forecastDrivers";
import { referenceLabel } from "../lib/monitoringWords";

const savedExplanation: unknown = JSON.parse(explanationText);
const LABELS: Record<TargetId, string> = { cpi: "Inflation", gdp: "GDP growth", payrolls: "Payrolls" };
const ORDER: TargetId[] = ["cpi", "gdp", "payrolls"];

export function ForecastDrivers({ forecasts, record, recordedAt, data = savedExplanation, savedModel = false }: {
  forecasts: RecordedForecast[]; record: string; recordedAt: string; data?: unknown; savedModel?: boolean;
}) {
  const titleId = useId();
  const [chosen, setChosen] = useState<TargetId>("cpi");
  const available = ORDER.filter((target) => forecasts.some((row) => row.target === target));
  const target = available.includes(chosen) ? chosen : available[0];
  const forecast = forecasts.find((row) => row.target === target);
  const row = forecast ? explanationFor(data, forecast, record, recordedAt) : null;
  const features = row ? [...row.features].sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)) : [];
  const scale = Math.max(...features.map((f) => Math.abs(f.contribution)), 1e-12);
  const net = features.reduce((sum, f) => sum + f.contribution, 0);
  const up = features.find((f) => f.contribution > 0);
  const down = features.find((f) => f.contribution < 0);

  return <div className="forecast-drivers" aria-labelledby={titleId}>
    <h3 id={titleId} className="t-h3">What moved this forecast?</h3>
    <p>Each bar shows how an input raises or lowers this particular LightGBM forecast relative to the model's starting value.
      These contributions describe the fitted model. They do not measure economic causes or what would happen if an indicator changed.</p>
    <div className="notes-filters" role="group" aria-label="Forecast to explain">
      {available.map((id) => <button key={id} type="button" className="notes-filter-chip"
        aria-pressed={id === target} onClick={() => setChosen(id)}>{LABELS[id]}</button>)}
    </div>
    {!row ? <p role="status">Explanation unavailable for this recorded forecast.</p> : <div aria-live="polite" aria-atomic="true">
      <h4>{LABELS[row.target]}, {referenceLabel(row.period, row.target === "gdp")}</h4>
      <dl className="drivers-equation">
        <div><dt>Model starting value</dt><dd className="num">{row.base_value.toFixed(4)}</dd></div>
        <div><dt>Net input contribution</dt><dd className="num">{signedContribution(net)}</dd></div>
        <div><dt>Recorded forecast</dt><dd className="num">{row.value.toFixed(4)}</dd></div>
      </dl>
      <p className="t-micro muted">Starting value + net contribution = forecast, before rounding.
        The starting value is TreeSHAP's expected model output. Contribution unit: {contributionUnit(row.target)}.</p>
      <p className="drivers-summary">
        {up ? `Largest upward contribution: ${up.label} (${signedContribution(up.contribution)}). ` : "No input has a positive contribution. "}
        {down ? `Largest downward contribution: ${down.label} (${signedContribution(down.contribution)}).` : "No input has a negative contribution."}
      </p>
      <p className="t-micro muted">Bars share a scale within this forecast. Read the values in {contributionUnit(row.target)}.</p>
      <div className="drivers-direction t-micro muted" aria-hidden="true"><span>Lowers forecast</span><span>Raises forecast</span></div>
      <ul className="drivers-list" aria-label="Signed input contributions">
        {features.map((feature) => <li key={feature.feature}>
          <div className="driver-label"><span>{feature.label}{feature.input_value === null && <span className="muted"> (missing input)</span>}</span><span className="num">{signedContribution(feature.contribution)}</span></div>
          <div className="driver-track" aria-hidden="true">
            <div className="driver-half driver-negative">{feature.contribution < 0 && <span style={{ width: `${100 * Math.abs(feature.contribution) / scale}%` }} />}</div>
            <div className="driver-half driver-positive">{feature.contribution > 0 && <span style={{ width: `${100 * feature.contribution / scale}%` }} />}</div>
          </div>
        </li>)}
      </ul>
      <details className="drivers-inputs"><summary>See the inputs and their units</summary>
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Inputs used in the explained forecast">
          <table className="monitoring-table"><caption>Transformed inputs at the recorded information cutoff. A missing input is handled by the tree; it is not zero.</caption>
            <thead><tr><th scope="col">Input</th><th scope="col">Value</th><th scope="col">Transformation</th></tr></thead>
            <tbody>{row.features.map((feature) => <tr key={feature.feature}><th scope="row">{feature.label} ({feature.feature})</th>
              <td className="num">{feature.input_value === null ? "Missing" : feature.input_value.toFixed(4)}</td><td>{feature.transform}</td></tr>)}</tbody>
          </table>
        </div>
      </details>
      <p className="t-micro muted">{savedModel
        ? "These contributions were calculated from the same fitted trees as the forecast. The saved model reproduces both the point and the explanation. "
        : "This explanation was calculated afterwards by replaying the recorded data and recipe. The reproduced points match the saved forecasts. The original fitted trees were not saved. "}
        Correlated inputs can share attribution, and missing inputs can still have a contribution.</p>
      <p><a href={savedModel ? `https://github.com/aansensei/macro-event-lab/blob/main/${record}`
        : "https://github.com/aansensei/macro-event-lab/blob/main/models/lightgbm_release_20261205_explanations.json"}
        target="_blank" rel="noopener noreferrer">{savedModel ? "Saved trees, inputs and explanation" : "Explanation values and input hashes"}</a>{" · "}
        <a href="https://github.com/aansensei/macro-event-lab/blob/main/docs/FORECAST_EXPLANATIONS.md"
          target="_blank" rel="noopener noreferrer">How to read and reproduce this explanation</a></p>
    </div>}
  </div>;
}
