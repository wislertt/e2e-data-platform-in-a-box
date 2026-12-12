"""Stage 1 smoke workload for `bake measure`: rows from Postgres through Debezium into Kafka, a schema in the registry, a Flink job and a Redis round trip."""

import json

from undercurrents.platform.core.compose import Compose
from undercurrents.platform.core.platform_core import Platform

PROFILE = ("--profile", "streaming")
SERVICES = (
    "oltp-postgres",
    "kafka",
    "debezium-connect",
    "schema-registry",
    "flink-jobmanager",
    "flink-taskmanager",
    "redis",
)
ROWS = 3
TOPIC = "smoke.public.payment"
CONNECTOR = {
    "name": "smoke",
    "config": {
        "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
        "plugin.name": "pgoutput",
        "database.hostname": "oltp-postgres",
        "database.port": "5432",
        "database.user": "postgres",
        "database.password": "postgres",
        "database.dbname": "payments",
        "topic.prefix": "smoke",
        "table.include.list": "public.payment",
    },
}
SCHEMA = {
    "schema": json.dumps(
        {
            "type": "record",
            "name": "Payment",
            "fields": [
                {"name": "id", "type": "int"},
                {"name": "amount", "type": "string"},
            ],
        }
    )
}


def run(platform: Platform) -> None:
    compose = platform.compose
    compose.run(*PROFILE, "up", "--detach", "--wait", *SERVICES)
    try:
        cdc_into_kafka(compose)
        _exec(
            compose,
            "debezium-connect",
            "curl --fail --silent --show-error -X POST"
            " -H 'Content-Type: application/vnd.schemaregistry.v1+json' --data @-"
            " http://schema-registry:8080/apis/ccompat/v7/subjects/smoke-value/versions",
            input=json.dumps(SCHEMA),
        )
        _exec(
            compose,
            "flink-jobmanager",
            "flink run /opt/flink/examples/streaming/WordCount.jar",
        )
        _exec(compose, "redis", "redis-cli SET smoke 1 && redis-cli GET smoke")
    finally:
        compose.run(*PROFILE, "rm", "--stop", "--force", "--volumes", *SERVICES)


def cdc_into_kafka(compose: Compose) -> None:
    """Insert rows into the OLTP Postgres and wait until Debezium has put each on its Kafka topic."""
    values = ", ".join(f"({i}, {i}.50)" for i in range(1, ROWS + 1))
    _exec(
        compose,
        "oltp-postgres",
        "psql -v ON_ERROR_STOP=1 -U postgres -d payments -c"
        f" 'CREATE TABLE payment (id int PRIMARY KEY, amount numeric); INSERT INTO payment VALUES {values}'",
    )
    _exec(
        compose,
        "debezium-connect",
        "curl --fail --silent --show-error -X POST -H 'Content-Type: application/json'"
        " --data @- http://localhost:8083/connectors",
        input=json.dumps(CONNECTOR),
    )
    out = _exec(
        compose,
        "kafka",
        "/opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092"
        f" --topic {TOPIC} --from-beginning --max-messages {ROWS} --timeout-ms 120000",
    )
    if (got := len(out.splitlines())) != ROWS:
        raise RuntimeError(f"{TOPIC} holds {got} change events, expected {ROWS}")


def _exec(compose: Compose, service: str, script: str, input: str | None = None) -> str:
    return compose.run(
        "exec", "-T", service, "sh", "-c", script, capture=True, input=input
    ).stdout
