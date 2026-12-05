// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { buildNotesIndex, NOTES } from "../lib/notesIndex";
import { About } from "./About";
import { Journal } from "./Journal";
import { Notes } from "./Notes";

Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });

const FIXTURE_NOTES = buildNotesIndex({
  "../../../notes/2026-12-10_cpi_november.md": "# November CPI\n\nInflation note lead.\n\n## 1. Setup\n\nInflation body.",
  "../../../notes/2026-12-04_payrolls_november.md": "# November payrolls\n\nPayrolls note lead.\n\n## 1. Known\n\nPayrolls body.\n\n## 2. Mechanism\n\nSecond section.",
});

let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});

afterEach(async () => {
  await act(async () => root.unmount());
  host.remove();
});

describe("Notes page", () => {
  it("opens with a featured review without duplicating it in the article list", () => {
    const html = renderToStaticMarkup(createElement(Notes));
    expect(html).toContain("In focus");
    expect(html).toContain("Econ Notes");
    expect((html.match(/I expected hiring to slow/g) ?? []).length).toBe(1);
    expect((html.match(/class="note-card /g) ?? []).length).toBe(NOTES.length);
  });
  it("shows a single plain sentence when no notes exist", () => {
    const html = renderToStaticMarkup(createElement(Notes, { notes: [] }));
    expect(html).toContain("No notes have been published yet.");
    expect(html).not.toContain("notes-filters");
  });

  it("hides the filter row when only one note exists", () => {
    const html = renderToStaticMarkup(
      createElement(Notes, { notes: FIXTURE_NOTES.slice(0, 1), now: new Date("2026-12-01T00:00:00Z") }),
    );
    expect(html).not.toContain("notes-filters");
    expect(html).toContain("Open, written before the release");
    expect(html).toContain('href="?page=journal"');
  });

  it("shows only populated target filter chips and filters the list with aria-pressed", async () => {
    await act(async () => {
      root.render(createElement(Notes, { notes: FIXTURE_NOTES, now: new Date("2026-12-06T00:00:00Z") }));
    });
    const chips = [...host.querySelectorAll<HTMLButtonElement>(".notes-filter-chip")];
    expect(chips.map((c) => c.textContent)).toEqual(["All", "Payrolls", "Inflation"]);
    expect(chips[0]?.getAttribute("aria-pressed")).toBe("true");
    expect(host.querySelectorAll(".note-card")).toHaveLength(2);
    expect(host.textContent).toContain("Released, result below");
    expect(host.textContent).toContain("Open, written before the release");

    await act(async () => {
      chips[1]!.click();
    });
    expect(chips[1]?.getAttribute("aria-pressed")).toBe("true");
    expect(chips[0]?.getAttribute("aria-pressed")).toBe("false");
    expect(host.querySelectorAll(".note-card")).toHaveLength(1);
    expect(host.textContent).toContain("November payrolls");
  });

  it("renders the post view with contents rail, About this note, and neighbouring links", () => {
    const html = renderToStaticMarkup(
      createElement(Notes, {
        slug: "2026-12-04_payrolls_november",
        notes: FIXTURE_NOTES,
        now: new Date("2026-12-01T00:00:00Z"),
      }),
    );
    expect(html).toContain("All notes");
    expect(html).toContain("PAYROLLS");
    expect(html).toContain("November payrolls");
    expect(html).toContain("About this note");
    expect(html).toContain("Open, written before the release");
    expect(html).toContain("section-rail");
    expect(html).toContain("Next note");
    expect(html).not.toContain("Previous note");
  });

  it("renders a plain message with a back link when a slug does not exist", () => {
    const html = renderToStaticMarkup(createElement(Notes, { slug: "does-not-exist", notes: FIXTURE_NOTES }));
    expect(html).toContain("Note not found");
    expect(html).toContain("All notes");
    expect(html).toContain('href="?page=notes"');
  });

  it("links Notes from About and Journal", () => {
    const aboutHtml = renderToStaticMarkup(createElement(About));
    expect(aboutHtml).toContain("Read the economist&#x27;s notes");
    expect(aboutHtml).toContain('href="?page=notes"');
    const journalHtml = renderToStaticMarkup(createElement(Journal));
    expect(journalHtml).toContain('href="?page=notes"');
  });

  it("labels a review by its writing date without claiming it was written before release", () => {
    const notes = buildNotesIndex({
      "2026-12-04_payrolls_november_review.md": "---\nkind: review\npublished: 2026-12-05\n---\n# Where I missed\n\nThe point was too high.\n\n## Result\n\nA dated review.",
    });
    const post = renderToStaticMarkup(createElement(Notes, {
      slug: notes[0]!.slug, notes, now: new Date("2026-12-06T00:00:00Z"),
    }));
    expect(post).toContain("Published 2026-12-05");
    expect(post).toContain("Dated review");
    expect(post).toContain("payroll-review.jpg");
    expect(post).not.toContain("This note was written before the release.");
    expect(post).not.toContain("Released, result below");
    const index = renderToStaticMarkup(createElement(Notes, { notes }));
    expect(index).toContain("Published 2026-12-05");
    expect(index).not.toContain("Open, written before the release");
    expect(index).not.toContain("kind: review");
  });

  it("changes sort order through the designed dropdown and preserves it when filtering", async () => {
    await act(async () => root.render(createElement(Notes, { notes: FIXTURE_NOTES })));
    const titles = () => [...host.querySelectorAll(".note-card-title")].map((node) => node.textContent);
    expect(titles()).toEqual(["November CPI", "November payrolls"]);
    const choose = async (label: string) => {
      const trigger = host.querySelector<HTMLButtonElement>('.notes-sort button[aria-haspopup="listbox"]')!;
      await act(async () => trigger.click());
      const option = [...host.querySelectorAll<HTMLElement>('[role="option"]')].find((node) => node.textContent?.includes(label))!;
      await act(async () => option.click());
    };
    await choose("Oldest first");
    expect(titles()).toEqual(["November payrolls", "November CPI"]);
    await act(async () => root.render(createElement(Notes, { notes: FIXTURE_NOTES, slug: "2026-12-04_payrolls_november" })));
    await act(async () => root.render(createElement(Notes, { notes: FIXTURE_NOTES })));
    expect(titles()).toEqual(["November payrolls", "November CPI"]);
    const chips = [...host.querySelectorAll<HTMLButtonElement>(".notes-filter-chip")];
    await act(async () => chips.find((b) => b.textContent === "Payrolls")!.click());
    expect(titles()).toEqual(["November payrolls"]);
    expect(host.querySelector(".notes-sort")!.textContent).toContain("Oldest first");
    await act(async () => chips.find((b) => b.textContent === "All")!.click());
    await choose("Title A to Z");
    expect(titles()).toEqual(["November CPI", "November payrolls"]);
  });

  it("loads the article image immediately and distinguishes publication from release", () => {
    const html = renderToStaticMarkup(createElement(Notes, {
      notes: FIXTURE_NOTES, slug: "2026-12-10_cpi_november",
    }));
    expect(html).toContain("Published 2026-11-25");
    expect(html).toContain("Release 2026-12-10");
    expect(html).toContain("cpi-preview.jpg");
    expect(html).toContain('loading="eager"');
    expect(html).toContain('fetchPriority="high"');
    expect(html).toContain('width="768" height="341"');
    expect(html).not.toContain('loading="lazy"');
    expect(html).not.toContain('class="note-post page-fade"');
  });
});
