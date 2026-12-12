from datetime import UTC, date, datetime

import pytest

from undercurrents.platform.stages.batch.hello import HelloRow, StageError, load_hello

DAY = date(2026, 12, 11)
LOADED_AT = datetime(2026, 12, 12, 6, 0, 0, 123456, tzinfo=UTC)


class FakeTable:
    """Stands in for Spark and Trino on one table: what one writes, the other reads."""

    def __init__(self, rows: list[HelloRow] | None = None) -> None:
        self.rows = list(rows or [])

    def write(self, row: HelloRow) -> None:
        self.rows.append(row)

    def read(self, business_date: date) -> list[HelloRow]:
        return [r for r in self.rows if r.business_date == business_date]


def test_the_row_for_the_business_day_carries_its_metadata_columns() -> None:
    table = FakeTable()

    row = load_hello(DAY, LOADED_AT, table, table)

    assert table.rows == [row]
    assert (row.business_date, row.loaded_at, row.source) == (
        DAY,
        LOADED_AT,
        "stage-2-stub",
    )


def test_the_stage_fails_when_trino_reads_a_different_row() -> None:
    other = HelloRow("hello", DAY, LOADED_AT.replace(microsecond=0), "stage-2-stub")

    with pytest.raises(StageError, match="Trino read"):
        load_hello(DAY, LOADED_AT, FakeTable(), FakeTable([other]))


def test_the_stage_fails_when_trino_reads_two_rows_for_the_day() -> None:
    row = HelloRow("hello", DAY, LOADED_AT, "stage-2-stub")

    with pytest.raises(StageError, match="Trino read"):
        load_hello(DAY, LOADED_AT, FakeTable(), FakeTable([row, row]))
