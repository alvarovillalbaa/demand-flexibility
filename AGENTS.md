# Working in demand-flexibility

Last updated: 2026-11-04

Implement EN-05 only. Read README.md, docs/provenance/EN-05-demand-flexibility.md,
docs/references/model.md and experiments/*protocol.json before editing behavior.
Keep runtime standard-library only and offline. Preserve immutable freezes,
first outcomes and any deviations. T2 means invented data, never field evidence.
FND-01 owns evidence envelopes; domain validation owns service feasibility.

Run `PYTHONPATH=src python3.12 -m unittest discover -s tests/unit`,
`PYTHONPATH=src python3.12 scripts/verify.py` and `git diff --check`.
Do not install dependencies or create environments when Storage Guard fails.
Do not extend this delivery into EN-03/04, providers or physical operation.

Use the [frozen replay procedure](docs/runbooks/frozen-replay.md) before running a study that checks historical paths or file hashes. Preserve the original bindings and outcomes.
