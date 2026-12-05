import type { MouseEvent } from "react";

import { noteStatus, type NoteEntry } from "../lib/notesIndex";
import { NOTE_TARGET_META } from "../lib/notesMeta";
import { noteImageUrl, notePresentation, warmNoteImage } from "../lib/notePresentation";
import { noteSearch } from "../lib/url";
import { Icon } from "./Icon";
import { StatusChip } from "./StatusChip";

function isPlainClick(event: MouseEvent<HTMLAnchorElement>): boolean {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
}

// renders a single clickable note summary card in the index list
export function NoteCard({
  note,
  now,
  onSelect,
  priority = false,
}: {
  note: NoteEntry;
  now?: Date;
  onSelect?: (slug: string) => void;
  priority?: boolean;
}) {
  const meta = NOTE_TARGET_META[note.target];
  const status = noteStatus(note.releaseTimestamp, now);
  const href = noteSearch(note.slug);
  const image = noteImageUrl(note.slug);
  const presentation = notePresentation(note.slug);

  function handleClick(event: MouseEvent<HTMLAnchorElement>) {
    if (!onSelect || !isPlainClick(event)) return;
    event.preventDefault();
    onSelect(note.slug);
  }

  return (
    <a className={`note-card${image ? " note-card-with-cover" : ""}`} href={href} onClick={handleClick}
      onPointerEnter={() => warmNoteImage(note.slug)} onFocus={() => warmNoteImage(note.slug)}>
      {image && <img className="note-card-cover" src={image} alt="" width="768" height="341"
        loading={priority ? "eager" : "lazy"} decoding="async" />}
      <div className="note-card-copy">
      <div className="note-card-top">
        <span className="note-target mono">{meta.monoLabel}</span>
        {note.kind === "review" ? <span className="note-status">Dated review</span> : <StatusChip status={status} />}
      </div>
      <h2 className="t-h3 note-card-title">{note.title}</h2>
      <p className="note-card-excerpt">{note.excerpt}</p>
      <div className="note-card-meta t-micro muted">
        <span className="mono num">{note.publishedDate ? <time dateTime={presentation?.publishedAt ?? note.publishedDate}>Published {note.publishedDate}</time> : "Publication date unavailable"}</span>
        <span className="mono num">{note.readingMinutes} min read</span>
        <Icon name="arrow-right" size={18} className="note-card-arrow" />
      </div>
      </div>
    </a>
  );
}
