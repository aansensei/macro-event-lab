import { useState, type MouseEvent } from "react";

import { Icon } from "../components/Icon";
import { NoteArt } from "../components/NoteArt";
import { NoteCard } from "../components/NoteCard";
import { RailPage, type RailSection } from "../components/SectionRail";
import { StatusChip } from "../components/StatusChip";
import { renderMarkdown } from "../lib/markdown";
import { adjacentNotes, getNoteBySlug, NOTES, noteStatus, type NoteEntry } from "../lib/notesIndex";
import { formatReleaseDateTime, NOTE_TARGET_META, NOTE_TARGETS, type NoteTarget } from "../lib/notesMeta";
import { noteSearch, pageSearch } from "../lib/url";

type FilterValue = "all" | NoteTarget;

// the line under the illustration on every notes page
const ART_CAPTION = "Keep the original forecast. Date the review.";

function isPlainClick(event: MouseEvent<HTMLAnchorElement>): boolean {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
}

function shortRailLabel(label: string): string {
  return label.length > 34 ? `${label.slice(0, 32)}...` : label;
}

function NotesIndexView({
  notes,
  now,
  onSelectNote,
}: {
  notes: readonly NoteEntry[];
  now?: Date;
  onSelectNote?: (slug: string | null) => void;
}) {
  const [filter, setFilter] = useState<FilterValue>("all");

  const availableTargets = NOTE_TARGETS.filter((target) => notes.some((note) => note.target === target));
  const showFilters = notes.length > 1;
  const activeFilter: FilterValue = filter === "all" || availableTargets.includes(filter) ? filter : "all";
  const visibleNotes = activeFilter === "all" ? notes : notes.filter((note) => note.target === activeFilter);

  return (
    <div className="notes-page page-fade">
      <p className="section-kicker">Economist's notes</p>
      <h1 className="t-h1">Forecasts, results and what changed</h1>
      <p className="about-lead">
        Forecast notes record a prediction before a scheduled release. Their original text stays unchanged.
        Separately dated reviews examine the result, the reasoning and changes to the forecasting process.
      </p>
      <NoteArt caption={ART_CAPTION} />

      {showFilters && (
        <div className="notes-filters" role="group" aria-label="Filter notes by target">
          <button
            type="button"
            className="notes-filter-chip"
            aria-pressed={activeFilter === "all"}
            onClick={() => setFilter("all")}
          >
            All
          </button>
          {availableTargets.map((target) => (
            <button
              key={target}
              type="button"
              className="notes-filter-chip"
              aria-pressed={activeFilter === target}
              onClick={() => setFilter(target)}
            >
              {NOTE_TARGET_META[target].label}
            </button>
          ))}
        </div>
      )}

      {visibleNotes.length === 0 ? (
        <p className="notes-empty muted">No notes have been published yet.</p>
      ) : (
        <ol className="notes-list">
          {visibleNotes.map((note) => (
            <li key={note.slug}>
              <NoteCard
                note={note}
                now={now}
                onSelect={onSelectNote ? (selectedSlug) => onSelectNote(selectedSlug) : undefined}
              />
            </li>
          ))}
        </ol>
      )}

      <p className="t-micro muted notes-cross-link">
        <a href={pageSearch("journal")}>Read the build journal</a>
      </p>
    </div>
  );
}

function NotePostView({
  slug,
  notes,
  now,
  onSelectNote,
}: {
  slug: string;
  notes: readonly NoteEntry[];
  now?: Date;
  onSelectNote?: (slug: string | null) => void;
}) {
  const note = getNoteBySlug(slug, notes);

  function goIndex(event: MouseEvent<HTMLAnchorElement>) {
    if (!onSelectNote || !isPlainClick(event)) return;
    event.preventDefault();
    onSelectNote(null);
  }

  function goNote(targetSlug: string) {
    return (event: MouseEvent<HTMLAnchorElement>) => {
      if (!onSelectNote || !isPlainClick(event)) return;
      event.preventDefault();
      onSelectNote(targetSlug);
    };
  }

  if (!note) {
    return (
      <div className="notes-page page-fade">
        <a className="notes-back" href={pageSearch("notes")} onClick={goIndex}>
          <span aria-hidden="true">&larr;</span>
          <span>All notes</span>
        </a>
        <h1 className="t-h1">Note not found</h1>
        <p className="notes-missing muted">No note matches that address.</p>
      </div>
    );
  }

  const meta = NOTE_TARGET_META[note.target];
  const status = noteStatus(note.releaseTimestamp, now);
  const { previous, next } = adjacentNotes(notes, note.slug);
  const railSections: RailSection[] = note.sections.map((section) => ({
    id: section.id,
    label: shortRailLabel(section.label),
  }));

  const article = (
    <article className="note-post page-fade">
      <a className="notes-back" href={pageSearch("notes")} onClick={goIndex}>
        <span aria-hidden="true">&larr;</span>
        <span>All notes</span>
      </a>

      <header className="note-post-head">
        <p className="note-target mono">{meta.monoLabel}</p>
        <h1 className="t-h1" id="note-top">{note.title}</h1>
        <div className="note-post-meta">
          {note.kind === "review" && <span className="mono num muted">Written {note.publishedDate}</span>}
          <span className="mono num muted">{formatReleaseDateTime(note.releaseDate, note.target)}</span>
          <span className="mono num muted">{note.readingMinutes} min read</span>
          {note.kind === "review" ? <span className="note-status">Dated review</span> : <StatusChip status={status} />}
        </div>
      </header>

      {note.kind === "review" ? (
        <figure className="note-art">
          <img className="note-art-svg" src={`${import.meta.env.BASE_URL}notes/forecast-review.png`}
            alt="A small researcher studies an opened forecast envelope beside an untouched notebook and a new review sheet."
            width="1536" height="1024" loading="lazy" />
          <figcaption className="note-art-caption mono">A new review leaves the original forecast intact. Illustration, not a data chart.</figcaption>
        </figure>
      ) : <NoteArt target={note.target} caption={ART_CAPTION} />}

      <div className="note-body">{renderMarkdown(note.body)}</div>

      <aside className="note-about" aria-labelledby="note-about-title">
        <h2 className="t-h3" id="note-about-title">About this note</h2>
        {note.kind === "review" ? (
          <ul className="note-about-lines">
            <li>This review was written on {note.publishedDate}.</li>
            <li>It is a retrospective or method review, not a new forecast for this release.</li>
            <li>The original forecast, reasoning and score remain unchanged.</li>
          </ul>
        ) : (
          <ul className="note-about-lines">
            <li>This note was written before the release.</li>
            <li>It is never edited after the release.</li>
            <li>A correction is a new dated section at the bottom.</li>
          </ul>
        )}
        <div className="note-about-status">
          {note.kind === "review" ? <span className="note-status">Dated review</span> : <StatusChip status={status} />}
        </div>
      </aside>

      {(previous || next) && (
        <nav className="note-pager" aria-label="Neighbouring notes">
          {previous && (
            <a className="note-pager-link note-pager-prev" href={noteSearch(previous.slug)} onClick={goNote(previous.slug)}>
              <span className="mono muted">Previous note</span>
              <span className="note-pager-title">{previous.title}</span>
              <span className="t-micro mono num muted">{previous.kind === "review" ? `Written ${previous.publishedDate}` : previous.releaseDate}</span>
            </a>
          )}
          {next && (
            <a className="note-pager-link note-pager-next" href={noteSearch(next.slug)} onClick={goNote(next.slug)}>
              <span className="mono muted">Next note</span>
              <span className="note-pager-title">{next.title}</span>
              <span className="t-micro mono num muted">{next.kind === "review" ? `Written ${next.publishedDate}` : next.releaseDate}</span>
              <Icon name="arrow-right" size={16} className="note-pager-arrow" />
            </a>
          )}
        </nav>
      )}
    </article>
  );

  return railSections.length > 0 ? <RailPage sections={railSections}>{article}</RailPage> : article;
}

// blog-style notes page with an index view and a single-note reading view
export function Notes({
  slug = null,
  notes = NOTES,
  now,
  onSelectNote,
}: {
  slug?: string | null;
  notes?: readonly NoteEntry[];
  now?: Date;
  onSelectNote?: (slug: string | null) => void;
}) {
  if (slug) return <NotePostView slug={slug} notes={notes} now={now} onSelectNote={onSelectNote} />;
  return <NotesIndexView notes={notes} now={now} onSelectNote={onSelectNote} />;
}
