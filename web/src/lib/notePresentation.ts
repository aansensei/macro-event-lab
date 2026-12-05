import catalog from "../../../notes/catalog.json";

export interface NotePresentation {
  publishedDate: string;
  publishedAt: string;
  commit: string;
  image: string;
  alt: string;
  caption: string;
  forecastRole?: "author" | "model";
  featured?: boolean;
}

const entries = catalog.entries as Record<string, NotePresentation>;

export function notePresentation(slug: string): NotePresentation | undefined {
  return Object.hasOwn(entries, slug) ? entries[slug] : undefined;
}

export function noteImageUrl(slug: string): string | null {
  const entry = notePresentation(slug);
  return entry ? `${import.meta.env.BASE_URL}notes/${entry.image}` : null;
}

// Start the same small image request on reading intent; the article reuses that cached URL.
export function warmNoteImage(slug: string): void {
  const src = noteImageUrl(slug);
  if (!src || typeof Image === "undefined") return;
  const image = new Image();
  image.src = src;
}
