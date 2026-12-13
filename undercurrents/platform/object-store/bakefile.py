import json
from pathlib import Path

import typer
from bake import command, console
from bakelib import PythonSpace

from object_store import (
    DEFAULT_OBJECT_STORE,
    IN_NETWORK_S3_ENDPOINT,
    Compose,
    Env,
    aws_config_path,
    current_project,
    get_store,
    project_network,
    write_aws_config,
)
from object_store.buckets import create_buckets, s3_client
from object_store.images import write_env
from object_store.naming import platform_buckets


class ObjectStoreBakebook(PythonSpace):
    env: Env = "d"
    object_store: str = DEFAULT_OBJECT_STORE
    image_registry: str = ""
    compose_project_name: str = ""
    local_aws_config: str = ""

    def _compose(self) -> Compose:
        project = current_project(
            self.env, Path(__file__).parent, self.compose_project_name
        )
        try:
            store = get_store(self.object_store)
        except ValueError as error:
            console.error(str(error), markup=False)
            raise typer.Exit(1) from error
        return Compose(project, store)

    @command()
    def up(self) -> None:
        """Write the image env file, start the object store named by OBJECT_STORE, wait until it is healthy, write `.aws/config` for it, and create the platform's missing buckets for ENV."""
        compose = self._compose()
        write_env(self.image_registry)
        self.ctx.run(compose.up_command(), env=compose.env())
        s3_address = compose.s3_address()
        write_aws_config(
            aws_config_path(Path(__file__).parent, self.local_aws_config),
            compose.store,
            s3_address,
        )
        # TODO(P0 PR 04): Terraform core creates the buckets, from the same platform.yaml
        created = create_buckets(
            s3_client(compose.store, s3_address), platform_buckets(self.env)
        )
        for name in created:
            console.echo(f"created bucket {name}", highlight=False)

    @command()
    def console(self) -> None:
        """Print the URL and login of the running object store's web console."""
        compose = self._compose()
        url = compose.console_url()
        if url is None:
            console.error(f"{compose.store.name} has no web console")
            raise typer.Exit(1)
        console.echo(url, highlight=False)
        console.echo(
            f"user {compose.store.root_user}, password {compose.store.root_secret}"
        )

    @command()
    def network(self) -> None:
        """Print, as JSON, the Docker network the object store runs on and its S3 endpoint on that network."""
        project = self._compose().project
        printed = {
            "network": project_network(project),
            "s3_endpoint": IN_NETWORK_S3_ENDPOINT,
        }
        console.echo(json.dumps(printed), highlight=False)

    @command()
    def down(self, volumes: bool = False) -> None:
        """Stop the object store and leave other components running; with --volumes also delete its data."""
        compose = self._compose()
        self.ctx.run(compose.down_command(volumes), env=compose.env())


bakebook = ObjectStoreBakebook()
