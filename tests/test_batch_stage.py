from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from undercurrents.platform.stages.batch.hello import HelloRow, StageError, load_hello

DAY = date(2026, 12, 11)
LOADED_AT = datetime(2026, 12, 12, 6, 0, 0, 123456, tzinfo=UTC)


class FakeTable:
    """Stands in for Spark and Trino on one insert-only table: what one writes, the other reads."""

    def __init__(self, rows: list[HelloRow] | None = None) -> None:
        self.rows = list(rows or [])

    def write(self, row: HelloRow) -> None:
        if not self.read(row.business_date):
            self.rows.append(row)

    def read(self, business_date: date) -> list[HelloRow]:
        return [r for r in self.rows if r.business_date == business_date]


class MicrosecondLosingTable(FakeTable):
    """A table whose reads drop the microseconds of `_loaded_at`."""

    def read(self, business_date: date) -> list[HelloRow]:
        return [
            replace(r, loaded_at=r.loaded_at.replace(microsecond=0))
            for r in super().read(business_date)
        ]


def test_the_row_for_the_business_day_carries_its_metadata_columns() -> None:
    table = FakeTable()

    row = load_hello(DAY, LOADED_AT, table, table)

    assert table.rows == [row]
    assert (row.business_date, row.loaded_at, row.source) == (
        DAY,
        LOADED_AT,
        "stage-2-stub",
    )


def test_a_rerun_of_a_loaded_business_day_keeps_the_existing_row() -> None:
    earlier = HelloRow("hello", DAY, LOADED_AT.replace(hour=5), "stage-2-stub")
    table = FakeTable([earlier])

    row = load_hello(DAY, LOADED_AT, table, table)

    assert row == earlier
    assert table.rows == [earlier]


def test_the_stage_fails_when_trino_reads_a_different_row() -> None:
    table = MicrosecondLosingTable()

    with pytest.raises(StageError, match="Trino read"):
        load_hello(DAY, LOADED_AT, table, table)


def test_the_stage_fails_when_trino_reads_two_rows_for_the_day() -> None:
    row = HelloRow("hello", DAY, LOADED_AT, "stage-2-stub")

    with pytest.raises(StageError, match="Trino read"):
        load_hello(DAY, LOADED_AT, FakeTable(), FakeTable([row, row]))
