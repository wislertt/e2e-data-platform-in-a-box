"""Stage 2 stub: one row per business day in `raw.hello`, written by Spark and read back by Trino."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

SOURCE = "stage-2-stub"


@dataclass(frozen=True)
class HelloRow:
    greeting: str
    business_date: date
    loaded_at: datetime
    source: str


class Writer(Protocol):
    def write(self, row: HelloRow) -> None: ...


class Reader(Protocol):
    def read(self, business_date: date) -> list[HelloRow]: ...


class StageError(RuntimeError):
    pass


def load_hello(
    business_date: date, loaded_at: datetime, writer: Writer, reader: Reader
) -> HelloRow:
    """Write the business day's row, then fail unless the reader sees one row for the day: the new row, or on a rerun the row loaded before."""
    loaded = reader.read(business_date)
    row = HelloRow("hello", business_date, loaded_at, SOURCE)
    writer.write(row)
    read = reader.read(business_date)
    if len(read) != 1 or read != (loaded or [row]):
        raise StageError(f"Trino read {read} for {business_date}, Spark wrote {row}")
    return read[0]
