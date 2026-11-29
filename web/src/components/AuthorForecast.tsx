import type { AuthorRecord } from "../data/ledgerTrack";
import { arenaValue } from "../lib/arenaWords";
import { noteSearch } from "../lib/url";

export function AuthorForecast({ record, unit }: { record: AuthorRecord; unit: string }) {
  const slug = record.note_path.slice("notes/".length, -3);
  return <aside className="briefing-forecasts" aria-label="Author's recorded forecast">
    <h4 className="t-label">Author's recorded forecast</h4>
    <p><strong className="num">{arenaValue(record.forecast)} {unit}</strong> from An Nguyen's published reasoning.</p>
    <p className="t-micro muted">Recorded <time dateTime={record.recorded_at_utc}>{record.recorded_at_utc.slice(0, 10)}</time>. {record.status === "pending" ? "Waiting for the first published number." : record.status === "late" ? "Excluded from scoring because it was recorded too late." : "Scored against the first published number in the live track record."}</p>
    <a href={noteSearch(slug)}>Read the reasoning behind this forecast</a>
  </aside>;
}
