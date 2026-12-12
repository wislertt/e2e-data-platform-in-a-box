# Version matrix: spike result

The version spike proved the matrix in [images.yaml](images.yaml) on 2026-12-12. Spark 4.1.4 with Iceberg 1.12.0's 4.1 runtime wrote one row to `pay.raw.hello` through Polaris 1.9.1 (Postgres metastore) onto RustFS 1.0.7, and Trino 484 read the same values back: an int, a string, a date, a decimal and a timestamp. Spark 3.5 was not needed, so it was not tried.

The spike lives on the `prototype/version-matrix` branch, which never merges. `spike/roundtrip.sh` runs the whole round trip as one command (about 50 seconds once images and jars are cached, on an arm64 Mac with 8 GB for Docker) and removes its containers, volumes and network when done.

## What failed along the way

- Polaris bootstrap failed on a fresh Postgres with `no schema has been selected to create in`. Polaris 1.9.1 connects with `currentSchema=POLARIS_SCHEMA` but does not create that schema. The spike creates it with a Postgres init script (`CREATE SCHEMA IF NOT EXISTS polaris_schema`). In P0, Terraform `core` should create it along with the Postgres roles, before `polaris-admin-tool bootstrap` runs.
- Nothing else failed. Two smaller findings: Trino 484 names the S3 file system switch `fs.s3.enabled`, not `fs.native-s3.enabled`, and `rc mb` is deprecated in favour of `rc bucket create`.

## Credentials

- Spark gets storage credentials only from Polaris. Its container has no AWS variables and its catalog config has no S3 keys; it sends `X-Iceberg-Access-Delegation: vended-credentials`. With that header removed, the write fails with `Unable to load credentials from any of the providers in the chain`.
- Trino also uses vended credentials: `iceberg.rest-catalog.vended-credentials-enabled=true`, no `s3.aws-access-key` and no AWS variables.
- Polaris calls STS `AssumeRole` on RustFS as a dedicated store user, `polaris-sts`, whose policy allows `s3:*` on the bucket and `sts:AssumeRole`. The catalog's storage config sets `endpoint`, `stsEndpoint`, `pathStyleAccess` and `region`, with no `roleArn`.
- Both principals get STS session credentials scoped to the table's prefix. Probing RustFS with those credentials: the writer (`sa-spark`, `CATALOG_MANAGE_CONTENT`) can list and write inside `pay/raw/hello/` only; the reader (`sa-trino`, read and list grants) can list inside it and cannot write inside or outside it; neither can list or write outside the table prefix.

## Open facts answered

- **Spark 4.1 with Polaris**: works through the Iceberg REST catalog with `iceberg-spark-runtime-4.1_2.13:1.12.0` and `iceberg-aws-bundle:1.12.0`. Polaris's own Spark plugin (for generic tables) exists only for Spark 3.5 and 4.0 at 1.9.1 (`plugins/spark/`); Iceberg tables do not need it. Spark logs a deprecation warning for the OAuth2 token endpoint fallback, so P0 code should set `oauth2-server-uri` explicitly.
- **RustFS STS**: `AssumeRole` works for a non-root user that has `sts:AssumeRole`, and RustFS enforces the session policy Polaris attaches (see the probe above).
- **RustFS admin API for users and policies**: works through the `rustfs/rc` CLI (`rc admin user add`, `rc admin policy create`, `rc admin policy attach`). RustFS serves the admin API under both `/rustfs/admin/v3` and the MinIO-compatible `/minio/admin/v3` paths. Rerunning these commands against existing users and policies (idempotence) was not tested; that belongs to the store setup step.

## Not covered

Load, idempotent reruns, Terraform locking on RustFS and Flink are out of the spike's scope (conformance work, P1 and P2).
