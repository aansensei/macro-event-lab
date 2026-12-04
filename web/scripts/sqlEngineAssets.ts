import { existsSync, lstatSync, readFileSync, readdirSync } from "node:fs";
import { join, resolve, sep } from "node:path";
import { createHash } from "node:crypto";

export const SQL_PACKAGE_VERSION = "1.33.1-dev65.0";

export function sqlEngineAvailable(directory: string): boolean {
  try {
    const file = join(directory, "manifest.json");
    if (!existsSync(file) || lstatSync(file).isSymbolicLink()) return false;
    const manifest = JSON.parse(readFileSync(file, "utf8"));
    if (manifest.schema_version !== 1 || manifest.package_version !== SQL_PACKAGE_VERSION || !Array.isArray(manifest.files)) return false;
    const root = resolve(directory) + sep;
    if (!manifest.files.some((entry: { path: string }) => entry.path === "engine.js")) return false;
    for (const variant of ["mvp", "eh"]) {
      if (!manifest.files.some((entry: { path: string }) => typeof entry.path === "string" && entry.path.includes(`duckdb-${variant}`) && entry.path.endsWith(".wasm"))) return false;
      if (!manifest.files.some((entry: { path: string }) => typeof entry.path === "string" && entry.path.includes(`duckdb-browser-${variant}.worker`) && entry.path.endsWith(".js"))) return false;
    }
    const manifestPaths = new Set<string>();
    const allEntriesValid = manifest.files.every((entry: { path: string; bytes: number; sha256: string }) => {
      if (typeof entry.path !== "string" || entry.path === "manifest.json" || manifestPaths.has(entry.path)
        || !/^[a-zA-Z0-9_./-]+$/.test(entry.path) || entry.path.split("/").includes("..")) return false;
      manifestPaths.add(entry.path);
      const path = resolve(directory, entry.path);
      if (!path.startsWith(root) || !existsSync(path) || lstatSync(path).isSymbolicLink()) return false;
      const bytes = readFileSync(path);
      return bytes.length > 0 && bytes.length === entry.bytes && createHash("sha256").update(bytes).digest("hex") === entry.sha256;
    });
    if (!allEntriesValid) return false;
    // Reject extra unmanifested files or symlinks because Vite emits the whole sql folder.
    const pending = [""];
    while (pending.length > 0) {
      const relative = pending.pop()!;
      for (const entry of readdirSync(join(directory, relative), { withFileTypes: true })) {
        if (entry.isSymbolicLink()) return false;
        const relPath = relative ? `${relative}/${entry.name}` : entry.name;
        if (entry.isDirectory()) { pending.push(relPath); continue; }
        if (relPath !== "manifest.json" && !manifestPaths.has(relPath)) return false;
      }
    }
    return true;
  } catch { return false; }
}
