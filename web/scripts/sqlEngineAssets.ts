import { existsSync, lstatSync, readFileSync } from "node:fs";
import { join, resolve, sep } from "node:path";
import { createHash } from "node:crypto";

export const SQL_PACKAGE_VERSION = "1.33.1-dev65.0";

export function sqlEngineAvailable(directory: string): boolean {
  try {
    const file = join(directory, "manifest.json");
    if (!existsSync(file)) return false;
    const manifest = JSON.parse(readFileSync(file, "utf8"));
    if (manifest.schema_version !== 1 || manifest.package_version !== SQL_PACKAGE_VERSION || !Array.isArray(manifest.files)) return false;
    const root = resolve(directory) + sep;
    if (!manifest.files.some((entry: { path: string }) => entry.path === "engine.js")) return false;
    for (const variant of ["mvp", "eh"]) {
      if (!manifest.files.some((entry: { path: string }) => typeof entry.path === "string" && entry.path.includes(`duckdb-${variant}`) && entry.path.endsWith(".wasm"))) return false;
      if (!manifest.files.some((entry: { path: string }) => typeof entry.path === "string" && entry.path.includes(`duckdb-browser-${variant}.worker`) && entry.path.endsWith(".js"))) return false;
    }
    return manifest.files.every((entry: { path: string; bytes: number; sha256: string }) => {
      if (typeof entry.path !== "string" || !/^[a-zA-Z0-9_./-]+$/.test(entry.path) || entry.path.split("/").includes("..")) return false;
      const path = resolve(directory, entry.path);
      if (!path.startsWith(root) || !existsSync(path) || lstatSync(path).isSymbolicLink()) return false;
      const bytes = readFileSync(path);
      return bytes.length > 0 && bytes.length === entry.bytes && createHash("sha256").update(bytes).digest("hex") === entry.sha256;
    });
  } catch { return false; }
}
