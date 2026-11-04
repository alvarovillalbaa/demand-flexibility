# Commands and file interfaces

Last updated: 2026-11-04

Python 3.11+ runs the SDK without installing packages. The verified interpreter
was Python 3.12.14. From the repository root:

```sh
PYTHONPATH=src python3.12 -m demand_flexibility demo
PYTHONPATH=src python3.12 -m demand_flexibility estimate --input examples/estimate-args.json
PYTHONPATH=src python3.12 -m demand_flexibility compose --input examples/compose-args.json
PYTHONPATH=src python3.12 -m demand_flexibility schedule --input examples/schedule-args.json
PYTHONPATH=src python3.12 -m demand_flexibility verify --input examples/verify-args.json
PYTHONPATH=src python3.12 scripts/consume.py --root . --artifact results/contracts/portfolio.artifact.json
```

Each CLI command emits JSON; `--output PATH` writes that JSON instead. Invalid
input exits 2. `examples/*-args.json` are complete keyword argument records for
the corresponding Python functions. Read them for ordinary JSON/tabular-array
input shapes. `schemas/flex.schema.json` defines six portable record types;
its structural checks do not replace trajectory checks.

`estimate(asset_state, scenario, horizon)` returns the exact model, discrete
power/energy constraints, initial state, UTC validity and snapshot digest.
`compose(envelopes, uncertainty_model)` rejects duplicate physical controls,
unaligned time axes and stale snapshots, and retains joint participation rows.
`schedule(request, envelope)` returns a constrained schedule, proposal verdicts,
activation ID, service obligation and fallback policy. Keyword options select
the reference, transparent rule or pointwise comparison. `verify(schedule,
counterfactual, protocol)` independently gates the planned trajectory, applies
revealed disturbances and reports baseline/delivered traces, service failures,
rebound, unrecovered obligations and scoped availability predictions.

```sh
PYTHONPATH=src python3.12 -m unittest discover -s tests/unit
PYTHONPATH=src python3.12 scripts/verify.py
PYTHONPATH=src python3.12 scripts/study.py main --replay
PYTHONPATH=src python3.12 scripts/check_source_export.py
git diff --check
```

Replay requires unchanged measured source hashes. The original pilot uses its
archived source because its rule predates the main correction; source-export
verification replays both implementations, checks all four CLI payloads and
disables Python networking. It removes only its own temporary directories.
This proves a gitless source export, not an installed distribution or a fresh
dependency installation.

`scripts/check_contracts.py --contracts-repo PATH` uses the existing FND-01
validator and its JSON Schema dependencies. Invoke it using an interpreter
where those dependencies already exist, with `PYTHONDONTWRITEBYTECODE=1` and
`PYTHONPATH=src`. The SDK does not depend on them. Verification reused an existing
environment read-only; no environments or dependencies were installed because
Storage Guard reported 15.3 GiB free against the 30 GiB reserve. Total tracked
fixtures and evidence remain bounded and compressed.

The optional external `no-mistakes` skill was unavailable. Its documented
installer command is `python3 scripts/install-external-skills.py --skill
no-mistakes --agent codex` in the skills owner repository. No installer ran;
local tests, independent arithmetic, artifact checks and exact replay supply
the actual evidence here. No hosted CI or external review is implied.
