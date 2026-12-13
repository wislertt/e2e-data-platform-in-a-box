import { connect, type S3 } from "./s3.ts"

// TODO(P0 PR 08, P0 PR 09): read raw.hello through Trino instead of the Parquet files
/** Write every hello row in `rawBucket` to `exp__hello.parquet` in `expBucket`, replacing the last export. */
export async function exportHello(s3: S3, rawBucket: string, expBucket: string): Promise<void> {
    const db = await connect(s3)
    try {
        await db.run(
            `copy (
                select * from read_parquet('s3://${rawBucket}/hello/*/*.parquet', hive_partitioning = false)
                order by _logical_date
            ) to 's3://${expBucket}/exp__hello.parquet' (format parquet)`
        )
    } finally {
        db.closeSync()
    }
}
