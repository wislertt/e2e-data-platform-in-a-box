# Research: PySpark, Scala or Java for a Spark batch job, and when Spark is oversized

Checked 2026-12-13 against primary sources (Apache Spark 4.3.0 docs and source, Apache Flink docs, release notes and FLIP-265, PyIceberg, Polars and DuckDB docs, PyPI, ECB pages and files). Every version and date below is from the source on that day.

The batch ingest leaf `producer/1-ingestion/batch-ingest` is planned as PySpark (the architecture's leaf list and stack table, and the README's "Why this language here"). Today it is a pyarrow stub. The stack table rejects Polars/DuckDB and Daft/Ray for batch compute without a stated reason. Its first job ingests ECB FX rates into `raw` Iceberg.

## The question

For a Spark batch job, when do teams write PySpark, Scala or Java? And when is Spark itself oversized compared with a single-node tool (PyIceberg, Polars, DuckDB) that writes Iceberg through an Iceberg REST catalog such as Polaris?

## Claims checked

| #   | Claim                                                                                                                                    | Verdict                                                                                           |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| 1   | DataFrame and SQL calls from any language build the same Catalyst plan and run on JVM executors, so built-in operations perform the same | Holds, with caveats [1][2][3][4]                                                                  |
| 2   | Plain Python UDFs pay for row serialization to Python workers; Arrow-optimized and pandas UDFs pay less                                  | Holds; Arrow is the default for Python UDFs since Spark 4.2 [5][6]                                |
| 3   | Typed Datasets exist only in Scala and Java                                                                                              | Holds [1]                                                                                         |
| 4   | Spark Connect lets a Python client run without a local JVM                                                                               | Holds: since 3.4; `pyspark-client` since 4.0 [3][7][8]                                            |
| 5   | Flink 2.0 removed the Scala APIs; PyFlink DataStream lags Java                                                                           | Partly: the notes name only DataStream and DataSet [9][10]; Python gaps are specific [11][12][13] |
| 6   | PyIceberg writes Iceberg through a REST catalog such as Polaris; Polars and DuckDB can write Iceberg                                     | Holds, with versions and limits below [14][15][16][17][18][19]                                    |
| 7   | ECB daily file holds one day, history files hold more, published around 16:00 CET on TARGET days, about 30 currencies                    | Holds: 29 currencies today [20][21]                                                               |

## 1. One engine for every language

The Spark SQL guide says: "When computing a result, the same execution engine is used, independent of which API/language you are using to express the computation" [1]. Every query goes through the same stages: parsed, analyzed and optimized logical plan, then physical plan (`EXPLAIN EXTENDED` prints all four) [2]. Spark Connect makes this concrete: its protocol is "unresolved logical plans", sent by a Python, Scala or other client to the same server [3].

The Python process only does work when Python code or data must run. On executors, "Python workers ... are not launched if a PySpark application does not require interaction between Python workers and JVMs. They are lazily launched only when Python native functions or data have to be handled, for example, when you execute pandas UDFs or PySpark RDD APIs" [4].

Caveats:

- The user docs checked never name "Catalyst". The optimizer is real (the `sql/catalyst` module in the Spark source), but the docs only say "optimizer" and "optimization rules" [2].
- "Equal performance" is an inference from "same execution engine". No primary source gives a benchmark.
- It holds for built-in functions only. Python UDFs, the RDD API, and moving data between Python and the JVM (`createDataFrame` from Python objects, `toPandas`, `collect`) run Python code and cost more.
- On the driver, classic PySpark talks to a JVM through Py4J [4]. That is per call, not per row, so it barely matters for a batch job.

## 2. Python UDF cost

The PySpark UDF guide: "Scalar Python UDFs rely on cloudpickle for serialization and deserialization, and encounter performance bottlenecks, particularly when dealing with large data inputs and outputs. We introduce Arrow-optimized Python UDFs to significantly improve performance" [5]. Arrow UDFs still run the function row by row, but move data in Arrow batches [6]. Pandas UDFs are vectorized: Spark splits columns into Arrow batches and calls the function once per batch [6].

The `useArrow` parameter appeared in Spark 3.5.0 (absent from the 3.4.0 source, present in 3.5.0) [22]. "Since Spark 4.2, Arrow optimization is enabled by default for regular Python UDFs" [6]. The docs give no numbers for the speedup. They also note a second gain: pickled UDFs coerce types loosely (falling back to `None` on mismatch), and Arrow UDFs coerce consistently [6].

## 3. Typed Datasets

"The Dataset API is available in Scala and Java. Python does not have the support for the Dataset API" [1]. In Scala `DataFrame` is a type alias for `Dataset[Row]`, and in Java it is `Dataset<Row>` [1]. A typed Dataset gives compile-time types for each record and lets `map` and `filter` run JVM lambdas per row with no Python worker.

## 4. Spark Connect and `pyspark-client`

Spark Connect arrived in Spark 3.4 as a client-server split, for PySpark first and Scala from 3.5 [3]. The Python client "does not use Py4J" [3], so it needs no JVM in the client process. A Spark server still runs somewhere: the client sends plans to it. With `local[*]`, PySpark starts that server in-process, which does start a JVM [3].

Spark 4.0 added "a new lightweight Python client (pyspark-client) at just 1.5 MB" [7]. On PyPI, `pyspark-client` started at 4.0.0 (2025-05-23); the latest is 4.3.0 (2026-10-30), a 1.7 MB sdist that depends on pandas, pyarrow, grpcio and a few small libraries [8]. The full `pyspark` 4.3.0 sdist is 456 MB because it bundles the JVM jars [8].

Limits: no RDD API and no `SparkContext`, no access to JVM internals such as `df._jdf`, and no built-in authentication [3].

## 5. Flink: Scala removed, PyFlink DataStream

FLIP-265 proposed deprecating "all customer-facing Scala APIs" in Flink 1.17 and removing them in 2.0, because the community's focus moved to Java and Scala support was stuck on 2.12.7 [9]. The Flink 2.0 release notes list what was removed: "Scala DataStream and DataSet API. Please migrate to the Java DataStream API" [10]. The notes do not mention the Scala Table API, so "Flink 2.0 removed the Scala APIs" is right for DataStream and DataSet and unverified beyond them. Scala users can still call the Java APIs from any Scala version [9]. Scala stays inside the table planner as internal code [9].

PyFlink DataStream covers the core of what the card features need, with named gaps:

- **Keyed state and timers: yes.** `KeyedProcessFunction` gives keyed state and event-time and processing-time timers. Timer registration goes "to the Java operator asynchronously", so a timer may fire "a little later than the actual time" [11].
- **Side outputs: yes.** `OutputTag` works in Python; the Java side output page has Python tabs [12].
- **Operator state: no.** "Operator state is still not supported in Python DataStream API" [13].
- **Broadcast state: partly.** `apply_to_keyed_state` "is not supported in PyFlink yet" [13].
- **Tuple and expression keys: Java only** [13].
- **State V2 (the async state API):** its doc page shows only Java examples [13].

Maturity is judged here by these documented gaps, not by a source that rates it. The architecture's choice of Java for the DataStream card features matches them.

## 6. Single-node tools that write Iceberg through REST

| Tool      | Version checked          | Write support                                                                                                                                                                                                     | Limits                                                                                                   |
| --------- | ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| PyIceberg | 0.12.0 (2026-09-01) [19] | `append`, `overwrite` (with a filter), `delete`, `upsert`, `dynamic_partition_overwrite`, from a pyarrow table [14]. Writes since 0.6.0 (2024-02-19) [19], per the release history; not checked against its notes | Streaming `RecordBatchReader` writes only to unpartitioned tables; fast append leaves more metadata [14] |
| Polars    | 2.2.0 (2026-11-24) [19]  | `DataFrame.write_iceberg(target, mode)` with `append` or `overwrite`; `target` is a table name or a PyIceberg `Table` [15]                                                                                        | Marked unstable: "may be changed at any point" [15]                                                      |
| DuckDB    | 2.0.1 (2026-11-20) [19]  | With a REST catalog attached: `CREATE TABLE`, `INSERT`, `UPDATE`, `DELETE`, `MERGE INTO`, `ALTER TABLE`, partitioned tables [16]                                                                                  | Writes need an attached catalog; merge-on-read and positional deletes only, no copy-on-write [16]        |

PyIceberg's REST catalog config takes `uri`, `warehouse`, a credential, and the `header.X-Iceberg-Access-Delegation: vended-credentials` header, and its docs have an Apache Polaris example [17]. Polaris "implements Iceberg's REST API" [18]; the Polaris home page lists Spark, Flink, Trino and others as clients, not PyIceberg [18], so the Polaris pairing rests on the PyIceberg docs.

DuckDB's Iceberg writes arrived in stages: initial writes in 1.4.0 (2025-09-16) [23], then `MERGE INTO`, `ALTER TABLE` and bucket and truncate partitioned writes in 1.5.3 [24]. Polars's page does not say when `write_iceberg` arrived. Polars needs PyIceberg installed to pass a `Table` (inferred from the signature) [15].

None of these were tested against this repo's Polaris and RustFS. The version spike proved only Spark and Trino.

## 7. ECB reference rates

The ECB publishes reference rates "around 16:00 CET" on working days "except on TARGET closing days", after a concertation around 14:10 CET [20]. It quotes 29 currencies against the euro; EUR/RUB is suspended "until further notice" [20]. The rates are "for information purposes only" [20].

The files, checked on 2026-12-13 [21]:

- `eurofxref-daily.xml`: one `Cube time` (2026-12-11), 29 rates.
- `eurofxref-hist-90d.xml`: 65 dates, 2026-09-14 to 2026-12-11 (about 90 calendar days of business days).
- `eurofxref-hist.xml`: 7,156 dates from 1999-01-04 to 2026-12-11, 8.2 MB.

So "about 30 rates a day" is right (29 today). A full backfill is about 200,000 rows.

## When teams pick which language

From the sources above:

- **PySpark** when the job is built-in DataFrame or SQL operations: same engine, same plan [1][4]. Python UDFs are acceptable when Arrow-optimized [5][6]. Spark Connect makes the client light [3][7].
- **Scala or Java** when the job needs typed Datasets [1], per-row JVM logic without a Python worker [4][5], the RDD API or `SparkContext` under Spark Connect [3], or JVM-only Spark libraries and connectors.
- **Java over Scala** on Flink, where Scala DataStream is gone in 2.0 [10]. Java over Python for Flink DataStream jobs that need operator state, full broadcast state or exact timers [11][13].

## When Spark is oversized

Spark pays for a JVM, a driver and executors to spread work across machines. A job that fits in one process's memory gains nothing from that. PyIceberg alone can append a pyarrow table to an Iceberg table through Polaris with vended credentials [14][17]. Polars and DuckDB add a DataFrame or SQL layer on top, DuckDB with the widest Iceberg write support of the three [15][16].

The trade-offs: each is a second Iceberg writer next to Spark (two Iceberg libraries to keep compatible with Polaris), Polars's writer is unstable [15], and none was proved in this repo's version spike.

## For this repo

- **PySpark costs nothing extra for the ECB job.** Parsing and writing are built-in DataFrame operations (read the XML, cast, write to Iceberg), so no Python worker starts and the plan is the one Scala would build [1][4]. Python matches the README's reason: the language of Airflow, the ML tools and bake.
- **Spark is oversized for ECB volume.** 29 rates a day, 200,000 rows for the full history [20][21]. PyIceberg (pyarrow append through Polaris) could do it in one process [14][17]; DuckDB (`INSERT` through an attached REST catalog) or Polars (`write_iceberg`, unstable) could too [15][16]. The stack table's rejection of Polars/DuckDB has no stated reason; "Spark is the batch engine the platform shows, and later batch jobs will need it" would be one, but that is a scope decision, not a size one. If the plan keeps Spark, write that reason into the stack table.
- **JVM languages fit elsewhere:** custom per-row logic that would otherwise be a Python UDF, typed Datasets, JVM-only Spark libraries and connectors, and Flink DataStream (Java, since Scala DataStream is gone and PyFlink lacks operator state and full broadcast state) [1][10][13]. That matches the README's Java row.
- **README correction:** "removed from Flink 2.0's APIs" is right for DataStream and DataSet; the release notes do not name the Scala Table API [10].

## Open questions

- Measure a PySpark ECB run (container start, JVM start, write) against a PyIceberg append on the same runner. Nothing here is measured.
- Prove PyIceberg or DuckDB against this repo's Polaris and RustFS with vended credentials before choosing either.
- Check whether the Scala Table API survived in Flink 2.0 (the module list of the 2.0 release).
- Confirm in the PyIceberg 0.6.0 release notes that it was the first version with writes.

## Sources

1. Spark SQL, DataFrames and Datasets Guide (4.3.0): https://spark.apache.org/docs/latest/sql-programming-guide.html
2. EXPLAIN (plan stages): https://spark.apache.org/docs/latest/sql-ref-syntax-qry-explain.html
3. Spark Connect overview: https://spark.apache.org/docs/latest/spark-connect-overview.html
4. Debugging PySpark (Py4J driver, lazy Python workers): https://spark.apache.org/docs/latest/api/python/development/debugging.html
5. Python UDFs and UDTFs user guide: https://spark.apache.org/docs/latest/api/python/user_guide/udfandudtf.html
6. Arrow in PySpark (Arrow Python UDFs, pandas UDFs, 4.2 default): https://spark.apache.org/docs/latest/api/python/tutorial/sql/arrow_pandas.html
7. Spark 4.0.0 release notes: https://spark.apache.org/releases/spark-release-4-0-0.html
8. PyPI JSON API: https://pypi.org/pypi/pyspark-client/json, https://pypi.org/pypi/pyspark/4.3.0/json
9. FLIP-265 Deprecate and remove Scala API support: https://cwiki.apache.org/confluence/display/FLINK/FLIP-265+Deprecate+and+remove+Scala+API+support
10. Flink 2.0 release notes: https://nightlies.apache.org/flink/flink-docs-release-2.0/release-notes/flink-2.0/, source https://github.com/apache/flink/blob/release-2.0/docs/content/release-notes/flink-2.0.md
11. PyFlink Process Function (2.2): https://nightlies.apache.org/flink/flink-docs-release-2.2/docs/dev/python/datastream/operators/process_function/
12. Side outputs (2.2, Python tabs): https://github.com/apache/flink/blob/release-2.2/docs/content/docs/dev/datastream/side_output.md
13. Working with State, Broadcast State, State V2 (2.2): https://github.com/apache/flink/blob/release-2.2/docs/content/docs/dev/datastream/fault-tolerance/state.md, https://github.com/apache/flink/blob/release-2.2/docs/content/docs/dev/datastream/fault-tolerance/broadcast_state.md, https://github.com/apache/flink/blob/release-2.2/docs/content/docs/dev/datastream/fault-tolerance/state_v2.md
14. PyIceberg API (write support): https://py.iceberg.apache.org/api/
15. Polars `DataFrame.write_iceberg` (2.2.0): https://docs.pola.rs/api/python/stable/reference/api/polars.DataFrame.write_iceberg.html
16. DuckDB Iceberg extension and Writing to Iceberg (2.0): https://duckdb.org/docs/2.0/core_extensions/iceberg/overview.html, https://duckdb.org/docs/2.0/core_extensions/iceberg/writing_to_iceberg.html
17. PyIceberg configuration (REST catalog, Polaris example): https://py.iceberg.apache.org/configuration/
18. Apache Polaris: https://polaris.apache.org/
19. PyPI JSON API: https://pypi.org/pypi/pyiceberg/json, https://pypi.org/pypi/polars/json, https://pypi.org/pypi/duckdb/json
20. ECB euro foreign exchange reference rates: https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html
21. ECB files: https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml, https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml, https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml
22. `udf` source, `useArrow` added between 3.4.0 and 3.5.0: https://github.com/apache/spark/blob/v3.5.0/python/pyspark/sql/functions.py, https://github.com/apache/spark/blob/v3.4.0/python/pyspark/sql/functions.py
23. Announcing DuckDB 1.4.0 LTS: https://duckdb.org/2025/09/16/announcing-duckdb-140
24. New DuckDB-Iceberg features in v1.5.3: https://duckdb.org/2026/05/29/new-iceberg-features
