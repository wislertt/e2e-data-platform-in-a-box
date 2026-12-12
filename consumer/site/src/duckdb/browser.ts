import { AsyncDuckDB, DuckDBDataProtocol, VoidLogger } from "@duckdb/duckdb-wasm"
import ehWorker from "@duckdb/duckdb-wasm/dist/duckdb-browser-eh.worker.js?url"
import ehWasm from "@duckdb/duckdb-wasm/dist/duckdb-eh.wasm?url"

let opened: Promise<AsyncDuckDB> | undefined

async function open(): Promise<AsyncDuckDB> {
    const db = new AsyncDuckDB(new VoidLogger(), new Worker(ehWorker))
    await db.instantiate(ehWasm)
    return db
}

/** Run one query over the named exports, fetched over HTTP from the site itself. */
export async function query(sql: string, exports: string[]): Promise<Record<string, unknown>[]> {
    opened ??= open()
    const db = await opened
    const base = new URL(import.meta.env.BASE_URL, location.href)
    for (const file of exports) {
        await db.registerFileURL(file, new URL(`exp/${file}`, base).href, DuckDBDataProtocol.HTTP, false)
    }
    const conn = await db.connect()
    try {
        return (await conn.query(sql)).toArray().map((row) => row.toJSON())
    } finally {
        await conn.close()
    }
}
