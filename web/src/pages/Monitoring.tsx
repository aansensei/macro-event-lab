import { useState } from "react";
import { AutomaticLightGBM } from "../components/AutomaticLightGBM";

import { HowToRead } from "../components/HowToRead";
import { MonitoringStudies } from "../components/MonitoringStudies";
import { PageGuide } from "../components/PageGuide";
import { ResourceError } from "../components/ResourceError";
import { RollingChart } from "../components/RollingChart";
import { RailPage, type RailSection } from "../components/SectionRail";
import { Select } from "../components/Select";
import { TargetSwitch } from "../components/TargetSwitch";
import { TrainingSnapshot } from "../components/TrainingSnapshot";
import type { ArenaTarget, TargetId } from "../data/arena";
import { loadLedgerTrack, type LedgerTrack } from "../data/ledgerTrack";
import { loadMonitoring, type Monitoring as MonitoringData, type MonitoringSeries } from "../data/monitoring";
import { useResource } from "../hooks/useResource";
import { contestantName, flaggedStretches, referenceLabel, stretchText } from "../lib/monitoringWords";

const RAIL: RailSection[] = [
  { id: "monitoring-top", label: "Top" },
  { id: "automatic-lightgbm", label: "Automatic LightGBM" },
  { id: "training-snapshot", label: "Training snapshot" },
  { id: "monitoring-now", label: "Latest windows" },
  { id: "monitoring-error", label: "Rolling error" },
  { id: "monitoring-coverage", label: "Rolling coverage" },
  { id: "monitoring-live", label: "Live record" },
  { id: "monitoring-intervals", label: "Range study" },
  { id: "monitoring-indicators", label: "Indicator study" },
];

const TARGETS: ArenaTarget[] = [
  { id: "gdp", label: "GDP growth", unit: "annualized percent q/q", frequency: "quarterly" },
  { id: "cpi", label: "Inflation", unit: "percent m/m", frequency: "monthly" },
  { id: "payrolls", label: "Payrolls", unit: "thousands of jobs", frequency: "monthly" },
];

const percent = (value: number) => `${(100 * value).toFixed(1)}%`;

function LatestTable({ series, quarterly, places }: { series: MonitoringSeries[]; quarterly: boolean; places: number }) {
  return <div className="table-scroll" tabIndex={0} role="region" aria-label="Latest full window of each contestant">
    <table className="monitoring-table">
      <caption>The latest full window of each contestant. Contestants cover different periods, so compare each only with the naive column beside it.</caption>
      <thead><tr><th scope="col">Contestant</th><th scope="col">Window ends</th><th scope="col">RMSE</th><th scope="col">Naive, same periods</th>
        <th scope="col">Share inside the 90% range</th><th scope="col">Flagged windows</th></tr></thead>
      <tbody>{series.map((item) => {
        const error = item.errors.at(-1);
        const coverage = item.coverage.at(-1);
        return <tr key={item.contestant}>
          <th scope="row">{contestantName(item.contestant)}</th>
          <td className="num">{error ? referenceLabel(error.end, quarterly) : "Too short"}</td>
          <td className="num">{error ? error.rmse.toFixed(places) : "Not available"}</td>
          <td className="num">{error && error.naive_rmse !== null ? error.naive_rmse.toFixed(places) : "Not available"}</td>
          <td className="num">{coverage ? `${percent(coverage.coverage_90)}${coverage.flagged ? ", flagged" : ""}` : "Not available"}</td>
          <td className="num">{coverage ? `${item.coverage.filter((window) => window.flagged).length} of ${item.coverage.length}` : "Not available"}</td>
        </tr>;
      })}</tbody>
    </table>
  </div>;
}

function LiveRecord({ target }: { target: TargetId }) {
  const { state, retry } = useResource<LedgerTrack>(loadLedgerTrack);
  if (state.kind === "loading") return <p className="state-banner" role="status">Loading the live record.</p>;
  if (state.kind === "error") return <ResourceError title="The live record could not be loaded" message={state.message} onRetry={retry} />;
  const rows = state.data.summary.filter((row) => row.target === target);
  const waiting = state.data.pending.filter((row) => row.target === target).reduce((total, row) => total + row.rows, 0);
  if (rows.length === 0) {
    return <p className="state-banner">No forecast recorded before publication has been scored for this target yet. {waiting} recorded {waiting === 1 ? "forecast is" : "forecasts are"} waiting for a release.</p>;
  }
  return <div className="table-scroll" tabIndex={0} role="region" aria-label="Scored forecasts recorded before publication">
    <table className="monitoring-table">
      <caption>Only forecasts written in the ledger before the number was published.</caption>
      <thead><tr><th scope="col">Contestant</th><th scope="col">Releases scored</th><th scope="col">MAE</th><th scope="col">RMSE</th></tr></thead>
      <tbody>{rows.map((row) => <tr key={row.model_id}><th scope="row">{row.model_id === "author" ? "Author" : contestantName(row.model_id)}</th>
        <td className="num">{row.n}</td><td className="num">{row.mae}</td><td className="num">{row.rmse}</td></tr>)}</tbody>
    </table>
  </div>;
}

function Body({ data }: { data: MonitoringData }) {
  const [targetId, setTargetId] = useState<TargetId>("gdp");
  const [chosen, setChosen] = useState("ridge");
  const target = TARGETS.find((item) => item.id === targetId)!;
  const quarterly = target.frequency === "quarterly";
  const places = targetId === "payrolls" ? 1 : 3;
  const series = data.series.filter((item) => item.target === targetId);
  const current = series.find((item) => item.contestant === chosen) ?? series[0];
  const unit = quarterly ? "quarters" : "months";
  const describe = (end: string) => referenceLabel(end, quarterly);
  const stretches = current ? flaggedStretches(current.coverage) : [];
  const name = current ? contestantName(current.contestant) : "";
  return <>
    <TargetSwitch targets={TARGETS} selected={targetId} onChange={setTargetId} />
    <section className="monitoring-section" aria-labelledby="monitoring-now">
      <h2 id="monitoring-now" className="t-h3">Latest windows</h2>
      <LatestTable series={series} quarterly={quarterly} places={places} />
    </section>
    {current && <div className="monitoring-picker"><span className="t-label" aria-hidden="true">Contestant in the charts</span><Select label="Contestant in the charts" value={current.contestant}
      options={series.map((item) => ({ value: item.contestant, label: contestantName(item.contestant) }))} onChange={setChosen} /></div>}
    <section className="monitoring-section" aria-labelledby="monitoring-error">
      <h2 id="monitoring-error" className="t-h3">Rolling error{current ? `: ${name}` : ""}</h2>
      {current && current.errors.length > 0 ? <>
        <RollingChart label={`Rolling root mean squared error of ${name}, ${target.label}`} ends={current.errors.map((row) => row.end)} describeEnd={describe}
          format={(value) => value.toFixed(value >= 100 ? 0 : places === 1 ? 1 : 2)}
          lines={[{ label: name, values: current.errors.map((row) => row.rmse), tone: "model" },
            ...(current.contestant === "naive" ? [] : [{ label: "Naive", values: current.errors.map((row) => row.naive_rmse), tone: "naive" as const }])]} />
        <HowToRead>
          <p>Each point is the error over the last {current.window} {unit} that {name} forecast, in {target.unit}. Lower is closer. The naive line repeats the previous first print and is measured on exactly the same periods. One extreme period, such as spring 2020, lifts every window that contains it, so a long raised plateau can be a single event.</p>
        </HowToRead>
      </> : <p className="state-banner">There are not enough scored forecasts for one full window yet.</p>}
    </section>
    <section className="monitoring-section" aria-labelledby="monitoring-coverage">
      <h2 id="monitoring-coverage" className="t-h3">Rolling coverage{current ? `: ${name}` : ""}</h2>
      {current && current.coverage.length > 0 ? <>
        <RollingChart label={`Rolling share of first prints inside the 90 percent range of ${name}, ${target.label}`} domain={[0, 1]}
          ends={current.coverage.map((row) => row.end)} describeEnd={describe} format={(value) => `${Math.round(100 * value)}%`}
          lines={[{ label: "Share inside the range", values: current.coverage.map((row) => row.coverage_90), tone: "model" }]}
          band={{ low: current.coverage.map((row) => row.coverage_90_lo), high: current.coverage.map((row) => row.coverage_90_hi) }}
          reference={{ value: data.level, label: "Promised 90%" }} marked={current.coverage.map((row) => row.flagged)} markedLabel="Flagged window" />
        {stretches.length === 0 ? <p>No window of {name} is flagged for this target.</p> : <>
          <p>Flagged stretches: even the upper end of the uncertainty range stayed below 90 percent.</p>
          <ul className="monitoring-flags">{stretches.map((stretch) => <li key={stretch.first}>{stretchText(stretch, quarterly)}</li>)}</ul>
        </>}
        <HowToRead>
          <p>Each point is the share of first prints inside the published range over the last {current.window} {unit} that had a range. The shaded area is a 95 percent Wilson interval of that share. A window is flagged when the whole area lies below 90 percent. Neighbouring windows share almost all their data and many contestants are checked, so a flag describes a stretch of history. It is not a statistical test.</p>
        </HowToRead>
      </> : <p className="state-banner">There are not enough forecasts with a range for one full window yet.</p>}
    </section>
    <section className="monitoring-section" aria-labelledby="monitoring-live">
      <h2 id="monitoring-live" className="t-h3">Live record</h2>
      <p>Everything above replays history. This part counts only forecasts that were written down before the number came out.</p>
      <LiveRecord target={targetId} />
    </section>
    <MonitoringStudies studies={data.studies} target={targetId} />
    <p className="muted">All windows as a table: <a href={`${import.meta.env.BASE_URL}data/monitoring.csv`} download>monitoring.csv</a>. Rules: the dated note of 30 November 2026 in the evaluation protocol.</p>
  </>;
}

export function Monitoring() {
  const { state, retry } = useResource(loadMonitoring);
  const heading = <><p className="section-kicker">Model monitoring</p><h1 className="t-h1">Are the models holding up?</h1></>;
  if (state.kind !== "ready") return <div className="monitoring-page page-fade">
    {heading}
    {state.kind === "loading" ? <p className="state-banner" role="status">Loading the monitoring data.</p>
      : <ResourceError title="Monitoring is not available" message={state.message} onRetry={retry} />}
  </div>;
  return <RailPage sections={RAIL}><div className="monitoring-page page-fade">
    <header id="monitoring-top">{heading}
      <p className="monitoring-lead">How the error and the honesty of each forecast range have moved over time, with data up to {state.data.information_date}. Results are preliminary and rank nobody.</p>
    </header>
    <PageGuide purpose="See whether a forecast has drifted: larger errors than before, or a range that stopped holding the number as often as promised."
      lookAt="The latest windows, then one contestant's two charts."
      limit="Why something drifted, or what happens next. A flag is a description, not a test." />
    <AutomaticLightGBM />
    <TrainingSnapshot />
    <Body data={state.data} />
  </div></RailPage>;
}
