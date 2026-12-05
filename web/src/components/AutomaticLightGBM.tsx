import { useState } from "react";
import type { TargetId } from "../data/arena";
import { loadAutoLightgbm } from "../data/autoLightgbm";
import { useResource } from "../hooks/useResource";
import { referenceLabel } from "../lib/monitoringWords";
import { ForecastDrivers } from "./ForecastDrivers";
import { ResourceError } from "./ResourceError";

const LABELS: Record<TargetId, string> = { cpi: "Inflation", gdp: "GDP growth", payrolls: "Payrolls" };
export function AutomaticLightGBM() {
  const { state, retry } = useResource(loadAutoLightgbm);
  const [target, setTarget] = useState<TargetId>("cpi");
  const data = state.kind === "ready" ? state.data : null;
  const status = data?.states.find((s) => s.target === target);
  const records = data?.records.filter((r) => r.forecasts[0].target === target)
    .sort((a, b) => b.forecasts[0].period.localeCompare(a.forecasts[0].period)) ?? [];
  const record = records[0];
  const forecast = record?.forecasts[0];
  return <section className="monitoring-section training-snapshot" aria-labelledby="automatic-lightgbm">
    <p className="section-kicker">Release cycle</p>
    <h2 id="automatic-lightgbm" className="t-h2">Automatic LightGBM forecasts</h2>
    <p>Each daily data build checks for a new release period. With fresh sources and a future release date,
      it fits one model, saves its trees and explains which inputs moved the forecast.
      Once a point is recorded, later builds keep it unchanged.</p>
    {state.kind === "loading" && <p role="status">Loading the automatic forecast check.</p>}
    {state.kind === "error" && <ResourceError title="Automatic forecast status is unavailable" message={state.message} onRetry={retry} />}
    {data && <>
      <p className="t-micro muted">Last check: <time dateTime={data.checked_at_utc}>{data.checked_at_utc.replace("T", " ").replace("Z", " UTC")}</time></p>
      <div className="notes-filters" role="group" aria-label="Automatic forecast target">
        {(Object.keys(LABELS) as TargetId[]).map((id) => <button key={id} type="button" className="notes-filter-chip"
          aria-pressed={id === target} onClick={() => setTarget(id)}>{LABELS[id]}</button>)}
      </div>
      <p className="state-banner" role="status">{status?.reason}{status?.period ? ` Period: ${referenceLabel(status.period, target === "gdp")}.` : ""}</p>
      {forecast && record ? <>
        <h3 className="t-h3">Latest saved cycle: {referenceLabel(forecast.period, target === "gdp")}</h3>
        <p><strong className="num">{forecast.value.toFixed(4)}</strong> {forecast.unit}. Release date: {forecast.release_date}.</p>
        <p>{forecast.lo === null ? `No headline range: ${forecast.calibration_n} of 40 required earlier errors are available.`
          : `90% range: ${forecast.lo.toFixed(4)} to ${forecast.hi!.toFixed(4)}, calibrated on 40 earlier errors. This is not a guarantee.`}</p>
        <ForecastDrivers forecasts={record.forecasts} record={record.source_record}
          recordedAt={record.source_record_created_at_utc} data={record} savedModel />
        {records.length > 1 && <details><summary>Earlier saved cycles ({records.length - 1})</summary><ul>
          {records.slice(1).map((r) => <li key={r.source_record}><a href={`https://github.com/aansensei/macro-event-lab/blob/main/${r.source_record}`}
            target="_blank" rel="noopener noreferrer">{referenceLabel(r.forecasts[0].period, target === "gdp")}: {r.forecasts[0].value.toFixed(4)} {r.forecasts[0].unit}</a></li>)}
        </ul></details>}
      </> : <p>No model has been issued by the automatic cycle for this target yet. The dated experiment below remains available.</p>}
    </>}
  </section>;
}
