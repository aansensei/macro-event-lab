import { arrayValue, countValue, dateValue, fetchPublicJson, objectValue, textValue } from "./publicData";

export interface ManifestInput { table: string; rows: number; sha256: string }
export interface RunManifest {
  built_at_utc: string; information_date: string; source_commit: string | null; python: string;
  packages: [string, string][]; constants: [string, string][]; inputs: ManifestInput[];
  scores: { rows: number; sha256: string };
}

export const MANIFEST_NOT_BUILT = "No build record has been published yet. It appears after the next full data build.";

function hash(value: unknown, length: number, where: string): string {
  const text = textValue(value, where);
  if (!new RegExp(`^[0-9a-f]{${length}}$`).test(text)) throw new Error(`${where}: expected a hexadecimal hash.`);
  return text;
}

// a constant is a number, a list of numbers or a small table of numbers, shown as one line of text
function describe(value: unknown): string {
  if (typeof value === "number") return String(value);
  if (Array.isArray(value)) return value.map(describe).join(", ");
  return Object.entries(objectValue(value, "Constant")).map(([key, item]) => `${key} ${describe(item)}`).join(", ");
}

export function parseRunManifest(value: unknown): RunManifest {
  const root = objectValue(value, "Build record");
  if (root.schema_version !== 1) throw new Error("Unsupported build record version.");
  const built = textValue(root.built_at_utc, "Build time");
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(built)) throw new Error("Invalid build time.");
  const scores = objectValue(root.scores, "Score table");
  return {
    built_at_utc: built,
    information_date: dateValue(root.information_date, "Information date"),
    source_commit: root.source_commit === null ? null : hash(root.source_commit, 40, "Source commit"),
    python: textValue(root.python, "Python version"),
    packages: Object.entries(objectValue(root.packages, "Packages")).map(([name, version]) => [name, textValue(version, name)]),
    constants: Object.entries(objectValue(root.constants, "Model constants")).map(([name, item]) => [name.replaceAll("_", " "), describe(item)]),
    inputs: arrayValue(root.inputs, "Input tables").map((raw) => {
      const row = objectValue(raw, "Input table");
      return { table: textValue(row.table, "Table"), rows: countValue(row.rows, "Rows"), sha256: hash(row.sha256, 64, "Table hash") };
    }),
    scores: { rows: countValue(scores.rows, "Score rows"), sha256: hash(scores.sha256, 64, "Score hash") },
  };
}

export async function loadRunManifest(fetchImpl: typeof fetch = fetch): Promise<RunManifest> {
  return parseRunManifest(await fetchPublicJson("run_manifest", MANIFEST_NOT_BUILT, fetchImpl));
}
