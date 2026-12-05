import { createHash } from "node:crypto";
import { readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { expect, it } from "vitest";
import { NOTES } from "./notesIndex";
import { noteImageUrl, notePresentation } from "./notePresentation";

it("gives every actual article a distinct small illustration and valid publication metadata", () => {
  const files = new Set<string>();
  const hashes = new Set<string>();
  for (const note of NOTES) {
    const entry = notePresentation(note.slug)!;
    expect(entry).toBeDefined();
    const date = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Chicago" }).format(new Date(entry.publishedAt));
    expect(entry.publishedDate).toBe(date);
    expect(entry.image).toMatch(/^[a-z0-9-]+\.jpg$/);
    expect(entry.alt.length).toBeGreaterThan(15);
    expect(["author", "model", undefined]).toContain(entry.forecastRole);
    const path = join(process.cwd(), "public", "notes", entry.image);
    expect(statSync(path).size).toBeLessThan(60_000);
    files.add(entry.image);
    hashes.add(createHash("sha256").update(readFileSync(path)).digest("hex"));
  }
  expect(files.size).toBe(NOTES.length);
  expect(hashes.size).toBe(NOTES.length);
  expect(noteImageUrl("unknown-note")).toBeNull();
});
