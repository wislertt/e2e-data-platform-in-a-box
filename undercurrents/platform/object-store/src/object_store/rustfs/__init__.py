from pathlib import Path


class RustFS:
    name = "rustfs"
    compose_file = Path(__file__).parent / "compose.yaml"
    # the root keys of a throwaway local store, never a secret
    root_user = "rustfsadmin"
    root_secret = "rustfsadmin"
    console_path = "/rustfs/console/"


STORE = RustFS()
