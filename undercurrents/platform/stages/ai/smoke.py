"""Stage 4 smoke workload for `bake measure`: Feast reads a feature from the Redis online store, and Ollama answers its API."""

import json

from undercurrents.platform.core.platform_core import Platform

PROFILE = ("--profile", "ai")
SERVICES = ("redis", "feast", "ollama")
FEATURE_REQUEST = {
    "features": ["card_features:amount_1d"],
    "entities": {"card_id": [1, 2]},
}
READ_FEATURES = (
    "import sys, urllib.request; print(urllib.request.urlopen(urllib.request.Request("
    "'http://localhost:6566/get-online-features', data=sys.stdin.read().encode(),"
    " headers={'Content-Type': 'application/json'})).read().decode())"
)


def run(platform: Platform) -> None:
    compose = platform.compose
    compose.run(*PROFILE, "up", "--detach", "--wait", *SERVICES)
    try:
        out = compose.run(
            "exec",
            "-T",
            "feast",
            "python3",
            "-c",
            READ_FEATURES,
            capture=True,
            input=json.dumps(FEATURE_REQUEST),
        ).stdout
        if "amount_1d" not in out:
            raise RuntimeError(f"Feast returned no card_features: {out}")
        compose.run("exec", "-T", "ollama", "ollama", "list")
    finally:
        compose.run(*PROFILE, "rm", "--stop", "--force", "--volumes", *SERVICES)
