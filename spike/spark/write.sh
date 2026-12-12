#!/usr/bin/env bash
# Spark writes one row to pay.raw.hello. No S3 keys here: S3FileIO gets them from Polaris (vended credentials).
set -euo pipefail
: "${SPARK_CREDENTIAL:?setup-polaris.sh writes it}"

exec /opt/spark/bin/spark-sql \
  --packages "org.apache.iceberg:${SPARK_RUNTIME}:${ICEBERG_VERSION},org.apache.iceberg:iceberg-aws-bundle:${ICEBERG_VERSION}" \
  --conf spark.jars.ivy=/ivy \
  --conf spark.sql.extensions=org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions \
  --conf spark.sql.catalog.pay=org.apache.iceberg.spark.SparkCatalog \
  --conf spark.sql.catalog.pay.type=rest \
  --conf spark.sql.catalog.pay.uri=http://polaris:8181/api/catalog \
  --conf spark.sql.catalog.pay.warehouse=pay \
  --conf "spark.sql.catalog.pay.credential=${SPARK_CREDENTIAL}" \
  --conf spark.sql.catalog.pay.scope=PRINCIPAL_ROLE:ALL \
  --conf spark.sql.catalog.pay.header.X-Iceberg-Access-Delegation=vended-credentials \
  --conf spark.sql.catalog.pay.io-impl=org.apache.iceberg.aws.s3.S3FileIO \
  --conf spark.sql.defaultCatalog=pay \
  --conf spark.sql.catalogImplementation=in-memory \
  --conf spark.sql.session.timeZone=UTC \
  -f /work/write.sql
