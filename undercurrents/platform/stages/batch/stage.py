"""Stage 2 on the platform core: start the batch profile, load the business day, stop the profile."""

from datetime import date, datetime
from typing import Any

from trino.dbapi import connect
from trino.exceptions import TrinoUserError

from undercurrents.platform.core.compose import Compose
from undercurrents.platform.core.platform_core import Platform
from undercurrents.platform.stages.batch.hello import HelloRow, load_hello

PROFILE = ("--profile", "batch")
SERVICES = ("trino",)
TRINO_PORT = 8080
CATALOG = "pay"
USER = "sa-trino"


class SparkWriter:
    def __init__(self, compose: Compose) -> None:
        self.compose = compose

    def write(self, row: HelloRow) -> None:
        self.compose.run(
            *PROFILE,
            "run",
            "--rm",
            "--no-deps",
            "spark",
            "--greeting",
            row.greeting,
            "--business-date",
            row.business_date.isoformat(),
            "--loaded-at",
            row.loaded_at.isoformat(),
            "--source",
            row.source,
        )


class TrinoReader:
    def __init__(self, compose: Compose) -> None:
        self.compose = compose

    def read(self, business_date: date) -> list[HelloRow]:
        """The day's rows; none before the first load has created the table."""
        try:
            rows = self._query(
                "SELECT greeting, _business_date, _loaded_at, _source"
                " FROM raw.hello WHERE _business_date = ?",
                business_date,
            )
        except TrinoUserError as error:
            # information_schema would need a view-listing grant sa-trino does not have
            if error.error_name == "TABLE_NOT_FOUND":
                return []
            raise
        return [HelloRow(*row) for row in rows]

    def _query(self, sql: str, *params: object) -> list[list[Any]]:
        host, port = self.compose.host_address("trino", TRINO_PORT).rsplit(":", 1)
        with connect(
            host=host, port=int(port), user=USER, catalog=CATALOG
        ) as connection:
            cursor = connection.cursor()
            cursor.execute(sql, params)
            return cursor.fetchall()


def run(platform: Platform, business_date: date, loaded_at: datetime) -> HelloRow:
    compose = platform.compose
    compose.run(*PROFILE, "up", "--detach", "--wait", *SERVICES)
    try:
        return load_hello(
            business_date, loaded_at, SparkWriter(compose), TrinoReader(compose)
        )
    finally:
        compose.run(*PROFILE, "rm", "--stop", "--force", *SERVICES)
