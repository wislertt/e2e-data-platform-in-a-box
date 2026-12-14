import { connect, type S3 } from "./s3.ts"

export type HelloSummary = { rowCount: number; lastLogicalDate: string }

/** The row count and the last logical date of the export in `expBucket`. */
export async function readHelloSummary(s3: S3, expBucket: string): Promise<HelloSummary> {
    const db = await connect(s3)
    try {
        const reader = await db.runAndReadAll(
            `select count(*)::integer as row_count,
                strftime(max(_logical_date), '%Y-%m-%d') as last_logical_date
            from read_parquet('s3://${expBucket}/exp__hello.parquet')`
        )
        const [row] = reader.getRowObjects()
        return { rowCount: Number(row.row_count), lastLogicalDate: String(row.last_logical_date) }
    } finally {
        db.closeSync()
    }
}
