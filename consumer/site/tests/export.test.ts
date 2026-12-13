import assert from "node:assert/strict"
import { randomUUID } from "node:crypto"
import { after, before, test } from "node:test"

import { CreateBucketCommand, ListObjectsV2Command, S3Client } from "@aws-sdk/client-s3"

import { exportHello } from "../src/export.ts"
import { connect, s3FromEnv } from "../src/s3.ts"

const s3 = s3FromEnv()
const client = new S3Client({
    endpoint: s3.endpoint,
    region: s3.region,
    forcePathStyle: true,
    credentials: { accessKeyId: s3.keyId, secretAccessKey: s3.secret },
})
const rawBucket = `raw-site-test-${randomUUID().slice(0, 6)}`
const expBucket = `exp-site-test-${randomUUID().slice(0, 6)}`
const db = await connect(s3)

async function putHelloRow(day: string): Promise<void> {
    await db.run(
        `copy (select 'hello from ${day}' as greeting, date '${day}' as _logical_date,
            timestamptz '2026-12-13 08:30:00+00' as _loaded_at, 'test' as _source)
        to 's3://${rawBucket}/hello/_logical_date=${day}/part-0.parquet' (format parquet)`
    )
}

async function rows(path: string): Promise<unknown[]> {
    const reader = await db.runAndReadAll(
        `select greeting, strftime(_logical_date, '%Y-%m-%d') as day from read_parquet('${path}')
        order by day`
    )
    return reader.getRowObjectsJson()
}

before(async () => {
    await client.send(new CreateBucketCommand({ Bucket: rawBucket }))
    await client.send(new CreateBucketCommand({ Bucket: expBucket }))
})

after(() => {
    db.closeSync()
    client.destroy()
})

test("the export puts every raw hello row into one exp__hello.parquet", async () => {
    await putHelloRow("2026-01-01")
    await putHelloRow("2026-01-02")

    await exportHello(s3, rawBucket, expBucket)

    const listed = await client.send(new ListObjectsV2Command({ Bucket: expBucket }))
    assert.deepEqual(
        listed.Contents?.map((item) => item.Key),
        ["exp__hello.parquet"]
    )
    assert.deepEqual(
        await rows(`s3://${expBucket}/exp__hello.parquet`),
        await rows(`s3://${rawBucket}/hello/*/*.parquet`)
    )
    assert.equal((await rows(`s3://${expBucket}/exp__hello.parquet`)).length, 2)
})
