from datetime import date, datetime
from typing import Annotated

import typer
from bake import command, console
from bakelib import PythonSpace
from botocore.exceptions import ClientError

from batch_ingest.hello import s3_client, write_hello


class BatchIngestBakebook(PythonSpace):
    @command()
    def write_hello(
        self,
        logical_date: Annotated[str, typer.Option(help="Logical date, YYYY-MM-DD")],
        loaded_at: Annotated[
            str, typer.Option(help="The run's `_loaded_at`, ISO 8601 with a zone")
        ],
        raw_bucket: Annotated[str, typer.Option(help="The raw bucket's full name")],
        s3_endpoint: Annotated[str, typer.Option(help="The store's S3 endpoint URL")],
    ) -> None:
        """Land the hello row of one logical date in the raw bucket, unless that day already has one."""
        day = date.fromisoformat(logical_date)
        loaded = datetime.fromisoformat(loaded_at)
        if loaded.tzinfo is None:
            console.error(f"--loaded-at {loaded_at!r} has no zone", markup=False)
            raise typer.Exit(1)
        try:
            wrote = write_hello(s3_client(s3_endpoint), raw_bucket, day, loaded)
        except ClientError as error:
            console.error(str(error), markup=False)
            raise typer.Exit(1) from error
        verb = "wrote" if wrote else "kept the existing"
        console.echo(f"{verb} hello row for {day} in {raw_bucket}", highlight=False)


bakebook = BatchIngestBakebook()
