import { createRequire } from "node:module"
import path from "node:path"

import {
    createDuckDB,
    DuckDBDataProtocol,
    NODE_RUNTIME,
    VoidLogger,
    type DuckDBBindings,
} from "@duckdb/duckdb-wasm/blocking"

const require = createRequire(import.meta.url)
const EXP_DIR = path.resolve("public", "exp")

let opened: Promise<DuckDBBindings> | undefined

async function open(): Promise<DuckDBBindings> {
    const bundle = (name: string) => ({
        mainModule: require.resolve(`@duckdb/duckdb-wasm/dist/duckdb-${name}.wasm`),
        mainWorker: require.resolve(`@duckdb/duckdb-wasm/dist/duckdb-node-${name}.worker.cjs`),
    })
    const db = await createDuckDB(
        { mvp: bundle("mvp"), eh: bundle("eh") },
        new VoidLogger(),
        NODE_RUNTIME
    )
    await db.instantiate()
    return db
}

/** Run one query over the named exports, each registered as a table file under its `<prefix>__<name>.parquet` name. */
export async function query(sql: string, exports: string[]): Promise<Record<string, unknown>[]> {
    opened ??= open()
    const db = await opened
    for (const file of exports) {
        db.registerFileURL(file, path.join(EXP_DIR, file), DuckDBDataProtocol.NODE_FS, false)
    }
    const conn = db.connect()
    try {
        return conn
            .query(sql)
            .toArray()
            .map((row) => row.toJSON())
    } finally {
        conn.close()
    }
}
