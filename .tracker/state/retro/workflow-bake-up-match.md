# The workflow test matches only lines starting with bake up

- **Automated checks**: `tests/test_workflows.py` catches only run lines that start with `bake up` or `bake down`, so `bake -C … up` or `docker compose up` in a workflow pass.

Seen: 2026-12-15
Missed: 0
