/** The published copy of a table, one folder above the engine file that asks for it. The address of the engine is a
 * parameter because the bundler rewrites a templated path that sits next to import.meta.url into an empty lookup. */
export function tableUrl(name: string, engineUrl: string): URL {
  return new URL(`../data/${name}.csv`, engineUrl);
}

/** Load the published tables before locking the database against external access. */
export async function prepareDatabase(
  db: { registerFileBuffer(name: string, bytes: Uint8Array): unknown },
  connection: { query(sql: string): unknown },
  load: (name: string) => Promise<Uint8Array>,
  signal: AbortSignal,
): Promise<void> {
  signal.throwIfAborted();
  await connection.query("SET autoinstall_known_extensions=false; SET memory_limit='128MB'");
  for (const name of ["arena_scores", "arena_forecasts", "revisions"]) {
    signal.throwIfAborted();
    const bytes = await load(name);
    signal.throwIfAborted();
    await db.registerFileBuffer(`${name}.csv`, bytes);
    await connection.query(`CREATE TABLE ${name} AS SELECT * FROM read_csv('${name}.csv', header=true, auto_detect=true)`);
  }
  await connection.query("SET enable_external_access=false; SET autoload_known_extensions=false; SET lock_configuration=true");
}
