# Evidence limits

Synthetic counterfactuals do not establish achievable savings at a real site.

## Frozen replay

[successors/lattice-feedback-v1/source-binding.json](successors/lattice-feedback-v1/source-binding.json) records or reads historical paths. Follow the [replay guide](docs/runbooks/frozen-replay.md) for those checks. File identity alone does not establish a successful numerical rerun. Missing or restricted inputs remain subject to the [original evidence limits](SOURCES.md).

The AFS layout check flags `docs/sources/`. The [frozen inputs](docs/runbooks/frozen-replay.md#current-checkout) must stay there until a separately versioned study can replace these bindings. Use [SOURCES.md](SOURCES.md) for new entries.
