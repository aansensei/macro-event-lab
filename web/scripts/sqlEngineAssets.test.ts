import { createHash } from "node:crypto";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, join, resolve, sep } from "node:path";
import { afterEach, expect, it } from "vitest";
import { sqlEngineAvailable, SQL_PACKAGE_VERSION } from "./sqlEngineAssets";

const directories: string[] = [];
afterEach(() => {
  for (const directory of directories.splice(0)) {
    if (!resolve(directory).startsWith(resolve(tmpdir()) + sep) || !basename(directory).startsWith("sql-assets-")) throw new Error("Unexpected test directory.");
    rmSync(directory, { recursive: true, force: true });
  }
});

it("requires a complete pinned build and rejects missing, changed or escaping assets", () => {
  const directory = mkdtempSync(join(tmpdir(), "sql-assets-"));
  directories.push(directory);
  expect(sqlEngineAvailable(directory)).toBe(false);
  const bytes = Buffer.from("fixture");
  const files = ["engine.js", "duckdb-mvp.wasm", "duckdb-eh.wasm", "duckdb-browser-mvp.worker.js", "duckdb-browser-eh.worker.js"].map((path) => ({ path, bytes: bytes.length, sha256: createHash("sha256").update(bytes).digest("hex") }));
  for (const file of files) writeFileSync(join(directory, file.path), bytes);
  const manifest = { schema_version: 1, package_version: SQL_PACKAGE_VERSION, files };
  writeFileSync(join(directory, "manifest.json"), JSON.stringify(manifest));
  writeFileSync(join(directory, "engine.js"), bytes);
  expect(sqlEngineAvailable(directory)).toBe(true);
  writeFileSync(join(directory, "manifest.json"), JSON.stringify({ ...manifest, files: files.slice(0, -1) }));
  expect(sqlEngineAvailable(directory)).toBe(false);
  writeFileSync(join(directory, "manifest.json"), JSON.stringify(manifest));
  writeFileSync(join(directory, "engine.js"), "changed");
  expect(sqlEngineAvailable(directory)).toBe(false);
  writeFileSync(join(directory, "manifest.json"), JSON.stringify({ ...manifest, files: [{ ...files[0], path: "../engine.js" }, files[1]] }));
  expect(sqlEngineAvailable(directory)).toBe(false);
  writeFileSync(join(directory, "manifest.json"), "invalid");
  expect(sqlEngineAvailable(directory)).toBe(false);
  writeFileSync(join(directory, "manifest.json"), JSON.stringify({ ...manifest, package_version: "unknown" }));
  expect(sqlEngineAvailable(directory)).toBe(false);
  writeFileSync(join(directory, "manifest.json"), JSON.stringify(manifest));
  writeFileSync(join(directory, "engine.js"), bytes);
  expect(sqlEngineAvailable(directory)).toBe(true);
  mkdirSync(join(directory, "assets"), { recursive: true });
  writeFileSync(join(directory, "assets/extra.js"), "extra");
  expect(sqlEngineAvailable(directory)).toBe(false);
});
