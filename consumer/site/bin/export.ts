import { exportHello } from "../src/export.ts"
import { s3FromEnv } from "../src/s3.ts"

const { RAW_BUCKET, EXP_BUCKET } = process.env
if (!RAW_BUCKET || !EXP_BUCKET) {
    throw new Error("RAW_BUCKET and EXP_BUCKET must be set")
}
await exportHello(s3FromEnv(), RAW_BUCKET, EXP_BUCKET)
console.log(`exported the hello rows of ${RAW_BUCKET} to s3://${EXP_BUCKET}/exp__hello.parquet`)
