"""Stage 2 stub job: replace the business day's row in pay.raw.hello. Runs inside the Spark image (Python 3.10)."""

import argparse
import os
from datetime import date, datetime

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    DateType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

POLARIS = "http://polaris:8181/api/catalog"
SCHEMA = StructType(
    [
        StructField("greeting", StringType(), False),
        StructField("_business_date", DateType(), False),
        StructField("_loaded_at", TimestampType(), False),
        StructField("_source", StringType(), False),
    ]
)


def main() -> None:
    parser = argparse.ArgumentParser()
    for name in ("--greeting", "--business-date", "--loaded-at", "--source"):
        parser.add_argument(name, required=True)
    args = parser.parse_args()

    spark = (
        SparkSession.builder.appName("stage-2-stub")
        .config(
            "spark.sql.extensions",
            "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
        )
        .config("spark.sql.catalog.pay", "org.apache.iceberg.spark.SparkCatalog")
        .config("spark.sql.catalog.pay.type", "rest")
        .config("spark.sql.catalog.pay.uri", POLARIS)
        .config("spark.sql.catalog.pay.oauth2-server-uri", f"{POLARIS}/v1/oauth/tokens")
        .config("spark.sql.catalog.pay.warehouse", "pay")
        .config("spark.sql.catalog.pay.credential", os.environ["SPARK_CREDENTIAL"])
        .config("spark.sql.catalog.pay.scope", "PRINCIPAL_ROLE:ALL")
        .config(
            "spark.sql.catalog.pay.header.X-Iceberg-Access-Delegation",
            "vended-credentials",
        )
        .config("spark.sql.catalog.pay.io-impl", "org.apache.iceberg.aws.s3.S3FileIO")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    spark.sql(
        "CREATE TABLE IF NOT EXISTS pay.raw.hello"
        " (greeting STRING, _business_date DATE, _loaded_at TIMESTAMP, _source STRING) USING iceberg"
    )
    row = (
        args.greeting,
        date.fromisoformat(args.business_date),
        datetime.fromisoformat(args.loaded_at),
        args.source,
    )
    spark.createDataFrame([row], SCHEMA).createOrReplaceTempView("day")
    # one commit that replaces the day's row, so a rerun of the day leaves one row
    spark.sql(
        "MERGE INTO pay.raw.hello t USING day s ON t._business_date = s._business_date"
        " WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *"
    )
    spark.stop()


if __name__ == "__main__":
    main()
