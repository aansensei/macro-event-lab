import { NoteArt } from "./NoteArt";
import { noteImageUrl, notePresentation } from "../lib/notePresentation";
import type { NoteTarget } from "../lib/notesMeta";

export function NoteHero({ slug, target }: { slug: string; target: NoteTarget }) {
  const entry = notePresentation(slug);
  const src = noteImageUrl(slug);
  if (!entry || !src) return <NoteArt target={target} caption="Keep the original forecast. Date the review." />;
  return (
    <figure className="note-art note-hero">
      <img className="note-art-svg" src={src} alt={entry.alt} width="768" height="341"
        loading="eager" fetchPriority="high" decoding="sync" />
      <figcaption className="note-art-caption mono">{entry.caption}</figcaption>
    </figure>
  );
}
