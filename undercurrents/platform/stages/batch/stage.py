"""Stage 2 on the platform core: start the batch profile, load the business day, stop the profile."""

import json
from datetime import date, datetime

from undercurrents.platform.core.compose import Compose, ComposeError
from undercurrents.platform.core.platform_core import Platform
from undercurrents.platform.stages.batch.hello import HelloRow, load_hello

PROFILE = ("--profile", "batch")
MISSING_TABLE = "Table 'pay.raw.hello' does not exist"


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
                "SELECT greeting, CAST(_business_date AS varchar) AS business_date,"
                " to_iso8601(_loaded_at) AS loaded_at, _source"
                f" FROM pay.raw.hello WHERE _business_date = DATE '{business_date.isoformat()}'"
            )
        except ComposeError as error:
            # information_schema would need a view-listing grant sa-trino does not have
            if MISSING_TABLE in str(error):
                return []
            raise
        return [
            HelloRow(
                r["greeting"],
                date.fromisoformat(r["business_date"]),
                datetime.fromisoformat(r["loaded_at"]),
                r["_source"],
            )
            for r in rows
        ]

    def _query(self, sql: str) -> list[dict[str, str]]:
        out = self.compose.run(
            "exec",
            "-T",
            "trino",
            "trino",
            "--output-format",
            "JSON",
            "--execute",
            sql,
            capture=True,
        ).stdout
        return [json.loads(line) for line in out.splitlines() if line.strip()]


def run(platform: Platform, business_date: date, loaded_at: datetime) -> HelloRow:
    compose = platform.compose
    compose.run(*PROFILE, "up", "--detach", "--wait", "trino")
    try:
        return load_hello(
            business_date, loaded_at, SparkWriter(compose), TrinoReader(compose)
        )
    finally:
        compose.run(*PROFILE, "rm", "--stop", "--force", "trino")
