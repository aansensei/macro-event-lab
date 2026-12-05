import { NOTES, type NoteEntry } from "../lib/notesIndex";
import { notePresentation, warmNoteImage } from "../lib/notePresentation";
import { noteSearch, pageSearch } from "../lib/url";
import { NoteCard } from "./NoteCard";
import { Icon } from "./Icon";

export function HomeNotes({ notes = NOTES }: { notes?: readonly NoteEntry[] }) {
  if (!notes.length) return null;
  const featured = notes.find((note) => notePresentation(note.slug)?.featured) ?? notes[0]!;
  const recent = notes.filter((note) => note.slug !== featured.slug).slice(0, 2);
  return <section className="home-notes" aria-labelledby="home-econ-notes">
    <div className="home-notes-heading">
      <div><p className="section-kicker">The reasoning behind the numbers</p><h2 id="home-econ-notes" className="t-h2">Econ Notes</h2></div>
      <a className="home-notes-all" href={pageSearch("notes")}>All notes <Icon name="arrow-right" size={16} /></a>
    </div>
    <p className="muted">What I expected, why I expected it, and what changed after the release.</p>
    <NoteCard note={featured} priority />
    {recent.length > 0 && <ul className="home-notes-recent" aria-label="More recent economics notes">
      {recent.map((note) => <li key={note.slug}><a href={noteSearch(note.slug)}
        onPointerEnter={() => warmNoteImage(note.slug)} onFocus={() => warmNoteImage(note.slug)}>
        <span className="t-micro muted">{note.kind === "review" ? "Review" : "Forecast"}{note.publishedDate ? ` · ${note.publishedDate}` : ""}</span>
        <span>{note.title}</span><Icon name="arrow-up-right" size={16} />
      </a></li>)}
    </ul>}
  </section>;
}
