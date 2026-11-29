import * as duckdb from "@duckdb/duckdb-wasm";
import mvp from "@duckdb/duckdb-wasm/dist/duckdb-mvp.wasm?url";
import mvpWorker from "@duckdb/duckdb-wasm/dist/duckdb-browser-mvp.worker.js?url";
import eh from "@duckdb/duckdb-wasm/dist/duckdb-eh.wasm?url";
import ehWorker from "@duckdb/duckdb-wasm/dist/duckdb-browser-eh.worker.js?url";
import { readSqlResult, type SqlSession } from "../src/lib/sqlQuery";
import { prepareDatabase } from "./setup";

export async function createSession(signal: AbortSignal): Promise<SqlSession> {
  const bundle = await duckdb.selectBundle({ mvp: { mainModule: mvp, mainWorker: mvpWorker }, eh: { mainModule: eh, mainWorker: ehWorker } });
  signal.throwIfAborted();
  const worker = new Worker(bundle.mainWorker!);
  const db = new duckdb.AsyncDuckDB({ log() {} }, worker);
  let closed = false;
  const close = () => { if (!closed) { closed = true; worker.terminate(); } };
  signal.addEventListener("abort", close, { once: true });
  try {
    await db.instantiate(bundle.mainModule);
    await db.open({ maximumThreads: 1 });
    const connection = await db.connect();
    await prepareDatabase(db, connection, async (name) => {
      const response = await fetch(new URL(`../data/${name}.csv`, import.meta.url), { signal });
      if (!response.ok) throw new Error(`The ${name} table could not be loaded. Try again.`);
      return new Uint8Array(await response.arrayBuffer());
    }, signal);
    return {
      async query(sql) {
        signal.throwIfAborted();
        const table = await connection.query(sql);
        return readSqlResult(table);
      },
      close() { signal.removeEventListener("abort", close); close(); },
    };
  } catch (error) { signal.removeEventListener("abort", close); close(); throw error; }
}
