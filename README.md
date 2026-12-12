# e2e-data-platform-in-a-box

A batch and streaming data platform for payments that runs in local Docker and free GitHub Actions.

Work in progress: the repo holds only its tooling so far. The roadmap (phases, exit criteria and what each phase builds) lands next, as roadmap notes in the `.tracker/` backlog.

## Development

```bash
bake setup-dev   # tools and the Python environment
bake lint        # every check CI runs
bake test
```

`ENV` picks the environment (`d`, `n` or `p`) and defaults to `d`.
