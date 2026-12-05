import { useState, type MouseEvent } from "react";

import { Icon } from "../components/Icon";
import { NoteCard } from "../components/NoteCard";
import { NoteHero } from "../components/NoteHero";
import { Select } from "../components/Select";
import { RailPage, type RailSection } from "../components/SectionRail";
import { StatusChip } from "../components/StatusChip";
import { renderMarkdown } from "../lib/markdown";
import { adjacentNotes, getNoteBySlug, NOTES, noteStatus, sortNotes, type NoteEntry, type NoteSort } from "../lib/notesIndex";
import { formatReleaseDateTime, NOTE_TARGET_META, NOTE_TARGETS, type NoteTarget } from "../lib/notesMeta";
import { noteSearch, pageSearch } from "../lib/url";
import { notePresentation, warmNoteImage } from "../lib/notePresentation";

type FilterValue = "all" | NoteTarget;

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
  filter,
  setFilter,
  sort,
  setSort,
}: {
  notes: readonly NoteEntry[];
  now?: Date;
  onSelectNote?: (slug: string | null) => void;
  filter: FilterValue;
  setFilter: (value: FilterValue) => void;
  sort: NoteSort;
  setSort: (value: NoteSort) => void;
}) {

  const availableTargets = NOTE_TARGETS.filter((target) => notes.some((note) => note.target === target));
  const showFilters = notes.length > 1;
  const activeFilter: FilterValue = filter === "all" || availableTargets.includes(filter) ? filter : "all";
  const visibleNotes = sortNotes(activeFilter === "all" ? notes : notes.filter((note) => note.target === activeFilter), sort);
  const featured = activeFilter === "all" && sort === "newest"
    ? visibleNotes.find((note) => notePresentation(note.slug)?.featured) : undefined;
  const listedNotes = visibleNotes.filter((note) => note.slug !== featured?.slug);

  return (
    <div className="notes-page page-fade">
      <header className="notes-editorial-head">
        <p className="section-kicker">The reasoning behind the numbers</p>
        <h1 className="t-h1">Econ Notes</h1>
        <p className="about-lead">What the models predict, what I expect, and what the first release tells us.</p>
        <p className="notes-editorial-rule t-micro muted">Forecasts recorded before publication. Reviews dated afterwards. The original call stays on the record.</p>
      </header>
      {featured && <section className="notes-featured" aria-labelledby="notes-featured-title">
        <h2 id="notes-featured-title" className="section-kicker">In focus</h2>
        <NoteCard note={featured} now={now} priority onSelect={onSelectNote ? (slug) => onSelectNote(slug) : undefined} />
      </section>}

      {showFilters && (
        <div className="notes-toolbar">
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
        <div className="notes-sort">
          <span className="notes-sort-label"><Icon name="list" size={16} /> Sort by</span>
          <Select label="Sort notes" value={sort} align="end"
            options={[{ value: "newest", label: "Newest first" }, { value: "oldest", label: "Oldest first" }, { value: "title", label: "Title A to Z" }]}
            onChange={(value) => { if (value === "newest" || value === "oldest" || value === "title") setSort(value); }} />
        </div>
        </div>
      )}
      {notes.length > 0 && <p className="notes-count t-micro muted" role="status">{visibleNotes.length} {visibleNotes.length === 1 ? "note" : "notes"}</p>}

      {visibleNotes.length === 0 ? (
        <p className="notes-empty muted">No notes have been published yet.</p>
      ) : (
        <ol className="notes-list">
          {listedNotes.map((note, index) => (
            <li key={note.slug}>
              <NoteCard
                note={note}
                priority={index < 2}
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
    <article className="note-post">
      <a className="notes-back" href={pageSearch("notes")} onClick={goIndex}>
        <span aria-hidden="true">&larr;</span>
        <span>All notes</span>
      </a>

      <header className="note-post-head">
        <p className="note-target mono">{meta.monoLabel}</p>
        <h1 className="t-h1" id="note-top">{note.title}</h1>
        <div className="note-post-meta">
          <span className="mono num muted">{note.publishedDate ? <time dateTime={note.publishedAt ?? note.publishedDate}>Published {note.publishedDate}</time> : "Publication date unavailable"}</span>
          <span className="mono num muted">{formatReleaseDateTime(note.releaseDate, note.target)}</span>
          <span className="mono num muted">{note.readingMinutes} min read</span>
          {note.kind === "review" ? <span className="note-status">Dated review</span> : <StatusChip status={status} />}
        </div>
      </header>

      <NoteHero slug={note.slug} target={note.target} />

      <div className="note-body">{renderMarkdown(note.body)}</div>

      <aside className="note-about" aria-labelledby="note-about-title">
        <h2 className="t-h3" id="note-about-title">About this note</h2>
        {note.kind === "review" ? (
          <ul className="note-about-lines">
            <li>This review was written on {note.writtenDate ?? note.publishedDate}.</li>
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
            <a className="note-pager-link note-pager-prev" href={noteSearch(previous.slug)} onClick={goNote(previous.slug)}
              onPointerEnter={() => warmNoteImage(previous.slug)} onFocus={() => warmNoteImage(previous.slug)}>
              <span className="mono muted">Previous note</span>
              <span className="note-pager-title">{previous.title}</span>
              <span className="t-micro mono num muted">{previous.publishedDate ? `Published ${previous.publishedDate}` : "Publication date unavailable"}</span>
            </a>
          )}
          {next && (
            <a className="note-pager-link note-pager-next" href={noteSearch(next.slug)} onClick={goNote(next.slug)}
              onPointerEnter={() => warmNoteImage(next.slug)} onFocus={() => warmNoteImage(next.slug)}>
              <span className="mono muted">Next note</span>
              <span className="note-pager-title">{next.title}</span>
              <span className="t-micro mono num muted">{next.publishedDate ? `Published ${next.publishedDate}` : "Publication date unavailable"}</span>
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
  const [filter, setFilter] = useState<FilterValue>("all");
  const [sort, setSort] = useState<NoteSort>("newest");
  if (slug) return <NotePostView slug={slug} notes={notes} now={now} onSelectNote={onSelectNote} />;
  return <NotesIndexView notes={notes} now={now} onSelectNote={onSelectNote}
    filter={filter} setFilter={setFilter} sort={sort} setSort={setSort} />;
}
