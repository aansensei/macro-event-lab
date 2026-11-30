import { loadRunManifest } from "../data/runManifest";
import { useResource } from "../hooks/useResource";
import { ExternalLink } from "./ExternalLink";

const REPOSITORY = "https://github.com/aansensei/macro-event-lab";

// what the published build was made from: versions, input hashes and the hash of the score table
export function RunManifestSection() {
  const { state } = useResource(loadRunManifest);
  return <section className="status-section status-manifest" aria-labelledby="status-build">
    <h2 id="status-build" className="t-h3">This build</h2>
    {state.kind === "loading" && <p className="muted" role="status">Loading the build record.</p>}
    {state.kind === "error" && <p className="muted">{state.message}</p>}
    {state.kind === "ready" && <>
      <p>Anyone can check whether two builds used the same inputs and produced the same scores by comparing these hashes.</p>
      <dl>
        <div><dt>Built at (UTC)</dt><dd className="mono">{state.data.built_at_utc}</dd></div>
        <div><dt>Source commit</dt><dd className="mono">{state.data.source_commit
          ? <ExternalLink href={`${REPOSITORY}/commit/${state.data.source_commit}`}>{state.data.source_commit.slice(0, 7)}</ExternalLink> : "Not recorded"}</dd></div>
        <div><dt>Python and packages</dt><dd className="mono">Python {state.data.python}; {state.data.packages.map(([name, version]) => `${name} ${version}`).join("; ")}</dd></div>
        {state.data.inputs.map((input) => <div key={input.table}><dt>Input {input.table} ({input.rows.toLocaleString("en-US")} rows)</dt>
          <dd className="mono">{input.sha256.slice(0, 16)}</dd></div>)}
        <div><dt>Score table ({state.data.scores.rows} rows)</dt><dd className="mono">{state.data.scores.sha256.slice(0, 16)}</dd></div>
      </dl>
      <details className="how-to-read">
        <summary>Model settings used by this build</summary>
        <dl>{state.data.constants.map(([name, value]) => <div key={name}><dt>{name}</dt><dd className="mono">{value}</dd></div>)}</dl>
      </details>
    </>}
  </section>;
}
