import { build } from "vite";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const version = "1.33.1-dev65.0";
const packagePath = join(root, "sql/node_modules/@duckdb/duckdb-wasm/package.json");
if (!existsSync(packagePath) || JSON.parse(readFileSync(packagePath, "utf8")).version !== version) {
  throw new Error("Install the pinned package first: npm install --prefix sql --ignore-scripts");
}
const output = join(root, "public/sql");
mkdirSync(output, { recursive: true });
const manifest = join(output, "manifest.json");
if (existsSync(manifest)) readFileSync(manifest, "utf8");
writeFileSync(manifest, JSON.stringify({ schema_version: 1, files: [] }));
await build({ configFile: false, root, base: "./", publicDir: false,
  build: { outDir: output, emptyOutDir: false, assetsInlineLimit: 0,
    rollupOptions: { input: join(root, "sql/engine.ts"), preserveEntrySignatures: "strict", output: { entryFileNames: "engine.js" } },
  },
});
// the bundler turns a templated asset path into a lookup in an empty object, which asks the server for "undefined"
if (readFileSync(join(output, "engine.js"), "utf8").includes("Object.assign({})[")) {
  throw new Error("The SQL engine bundle holds an empty address lookup; its table downloads would fail.");
}
const files = [];
const pending = [""];
while (pending.length) {
  const folder = pending.pop();
  for (const entry of readdirSync(join(output, folder), { withFileTypes: true })) {
    if (entry.isSymbolicLink() || entry.name === "manifest.json") continue;
    const path = folder ? `${folder}/${entry.name}` : entry.name;
    if (entry.isDirectory()) { pending.push(path); continue; }
    const bytes = readFileSync(join(output, path));
    if (bytes.length === 0) throw new Error(`SQL asset is empty: ${path}`);
    files.push({ path, bytes: bytes.length, sha256: createHash("sha256").update(bytes).digest("hex") });
  }
}
writeFileSync(manifest, JSON.stringify({ schema_version: 1, package_version: version, files }, null, 2) + "\n");
console.log("Built local SQL assets. Verify browser execution before enabling VITE_SQL_ENABLED=true.");
