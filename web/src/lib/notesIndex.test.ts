import { describe, expect, it, vi } from "vitest";

import {
  adjacentNotes,
  buildNotesIndex,
  estimateReadingMinutes,
  extractExcerpt,
  extractSections,
  getNoteBySlug,
  NOTES,
  noteForRelease,
  noteStatus,
  parseNoteFilename,
  sortNotes,
  reviewForPeriod,
} from "./notesIndex";

describe("notesIndex", () => {
  it("parses valid note file names and rejects malformed ones", () => {
    expect(parseNoteFilename("../../../notes/2026-12-04_payrolls_november.md")).toEqual({
      slug: "2026-12-04_payrolls_november",
      releaseDate: "2026-12-04",
      target: "payrolls",
      period: "november",
    });
    expect(parseNoteFilename("2026-12-10_cpi_november.md")?.target).toBe("cpi");
    expect(parseNoteFilename("2026-12-23_gdp_q3-third.md")?.target).toBe("gdp");
    expect(parseNoteFilename("bad_name.md")).toBeNull();
    expect(parseNoteFilename("2026-13-45_payrolls_november.md")).toBeNull();
    expect(parseNoteFilename("2026-12-04_unknown_november.md")).toBeNull();
  });

  it("extracts the first paragraph after the title and trims at a word boundary only when needed", () => {
    const shortMd = "# Title\n\nShort lead paragraph.\n\n## 1. Next";
    expect(extractExcerpt(shortMd)).toBe("Short lead paragraph.");

    const longLead = "Word ".repeat(45).trim();
    const trimmed = extractExcerpt(`# Title\n\n${longLead}\n\n## 1. Next`, 160);
    expect(trimmed.endsWith("...")).toBe(true);
    expect(trimmed.length).toBeLessThanOrEqual(163);
    expect(trimmed.slice(0, -3).endsWith("Word")).toBe(true);
  });

  it("computes reading minutes at 200 words per minute with a minimum of 1", () => {
    expect(estimateReadingMinutes("")).toBe(1);
    expect(estimateReadingMinutes("one two three")).toBe(1);
    expect(estimateReadingMinutes("word ".repeat(201))).toBe(2);
    expect(estimateReadingMinutes("word ".repeat(400))).toBe(2);
    expect(estimateReadingMinutes("word ".repeat(401))).toBe(3);
  });

  it("computes open and released status from the UTC release timestamp", () => {
    expect(noteStatus("2026-12-04T13:30:00Z", new Date("2026-12-04T13:29:59Z"))).toBe("open");
    expect(noteStatus("2026-12-04T13:30:00Z", new Date("2026-12-04T13:30:00Z"))).toBe("released");
  });

  it("sorts notes newest first, skips invalid names with an error log, and finds neighbours", () => {
    const onError = vi.fn();
    const list = buildNotesIndex(
      {
        "../../../notes/2026-11-06_payrolls_october.md": "# October payrolls\n\nEarlier note.\n\n## 1. Context\n\nBody.",
        "../../../notes/2026-12-10_cpi_november.md": "# November CPI\n\nLatest note.\n\n## 1. Context\n\nBody.",
        "../../../notes/2026-12-04_payrolls_november.md": "# November payrolls\n\nMiddle note.\n\n## 1. Context\n\nBody.",
        "../../../notes/README.md": "# Not a note",
      },
      onError,
    );
    expect(onError).toHaveBeenCalledTimes(1);
    expect(list.map((entry) => entry.slug)).toEqual([
      "2026-12-10_cpi_november",
      "2026-12-04_payrolls_november",
      "2026-11-06_payrolls_october",
    ]);
    expect(adjacentNotes(list, "2026-12-04_payrolls_november")).toEqual({
      previous: list[2],
      next: list[0],
    });
    expect(adjacentNotes(list, "2026-12-10_cpi_november").next).toBeNull();
    expect(adjacentNotes(list, "2026-11-06_payrolls_october").previous).toBeNull();
    expect(getNoteBySlug("2026-12-04_payrolls_november", list)?.title).toBe("November payrolls");
  });

  it("loads the real note with the original sections and its dated outcome addition", () => {
    const note = getNoteBySlug("2026-12-04_payrolls_november", NOTES);
    expect(note).toBeDefined();
    expect(note!.target).toBe("payrolls");
    expect(note!.releaseDate).toBe("2026-12-04");
    const sections = extractSections(note!.body);
    expect(sections).toHaveLength(7);
    expect(sections[5]!.label).toContain("Outcome recorded on 5 December 2026 UTC");
    expect(sections[6]!.label).toBe("7. What held and what did not (added 2026-12-19)");
  });

  it("keeps a dated review out of release forecast links and strips its metadata from the article", () => {
    const notes = buildNotesIndex({
      "2026-12-04_payrolls_november_review.md": "---\nkind: review\npublished: 2026-12-05\n---\n# Looking back\n\nThe forecast missed.\n\n## Result\n\nA dated review.",
      "2026-12-04_payrolls_november.md": "# Original forecast\n\nOriginal reasoning.",
    });
    const review = notes.find((entry) => entry.kind === "review")!;
    expect(review.publishedDate).toBe("2026-12-05");
    expect(review.title).toBe("Looking back");
    expect(review.excerpt).toBe("The forecast missed.");
    expect(review.body).not.toContain("kind: review");
    expect(noteForRelease("payrolls", "2026-12-04", notes)?.title).toBe("Original forecast");
    expect(noteForRelease("payrolls", "2026-12-04", [review])).toBeUndefined();
  });

  it("rejects review metadata without a valid writing date", () => {
    const onError = vi.fn();
    expect(buildNotesIndex({
      "2026-12-04_payrolls_review.md": "---\nkind: review\npublished: 2026-02-30\n---\n# Review",
      "2026-12-10_cpi_review.md": "---\nkind: review\n---\n# Review",
    }, onError)).toEqual([]);
    expect(onError).toHaveBeenCalledTimes(2);
  });

  it("orders by publication rather than the future release date and leaves its input unchanged", () => {
    const original = NOTES.map((note) => note.slug);
    const newest = sortNotes(NOTES, "newest");
    expect(newest[0]!.publishedDate).toBe(NOTES.map((note) => note.publishedDate!).sort().at(-1));
    const gdp = newest.find((note) => note.target === "gdp")!;
    expect(gdp.releaseDate).toBe("2027-01-28");
    expect(gdp.publishedDate).toBe("2026-12-05");
    expect(sortNotes(NOTES, "oldest")[0]!.slug).toBe("2026-12-04_payrolls_november");
    expect(sortNotes(NOTES, "oldest")[1]!.slug).toBe("2026-12-10_cpi_november");
    expect(sortNotes(NOTES, "title").map((n) => n.title)).toEqual(
      [...NOTES].map((n) => n.title).sort((a, b) => a.localeCompare(b, "en")),
    );
    expect(NOTES.map((note) => note.slug)).toEqual(original);
    const unknown = { ...NOTES[0]!, slug: "undated", publishedDate: undefined, publishedAt: undefined };
    expect(sortNotes([unknown, ...NOTES], "newest").at(-1)?.slug).toBe("undated");
    expect(sortNotes([unknown, ...NOTES], "oldest").at(-1)?.slug).toBe("undated");
  });
});

describe("noteForRelease", () => {
  it("links an outcome review only to its reference period and matching first estimate", () => {
    expect(reviewForPeriod("payrolls", "2026-11-01", -6)?.slug).toBe("2026-12-04_payrolls_november_review");
    expect(reviewForPeriod("payrolls", "2026-11-01", 6)).toBeUndefined();
    expect(reviewForPeriod("cpi", "2026-11-01", -0.1)?.slug).toBe("2026-12-10_cpi_november_review");
    expect(reviewForPeriod("gdp", "2026-10-01")).toBeUndefined();
  });
  it("keeps the author's CPI reasoning link when a newer model article is published", () => {
    expect(noteForRelease("cpi", "2026-12-10")?.slug).toBe("2026-12-10_cpi_november");
  });
  it("finds the note written for a release by target and date and nothing else", () => {
    const payrolls = NOTES.find((entry) => entry.target === "payrolls" && entry.kind === "forecast");
    expect(payrolls).toBeDefined();
    expect(noteForRelease("payrolls", payrolls!.releaseDate)).toBe(payrolls);
    expect(noteForRelease("cpi", payrolls!.releaseDate)).toBeUndefined();
    expect(noteForRelease("payrolls", "1999-01-01")).toBeUndefined();
    expect(noteForRelease("payrolls", null)).toBeUndefined();
  });
});
