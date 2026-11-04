# demand-flexibility

Last updated: 2026-11-04

EN-05: offline, service-constrained demand-flexibility SDK and synthetic
counterfactual benchmark. Python 3.11+; standard library only.

```sh
PYTHONPATH=src python3.12 -m demand_flexibility demo
PYTHONPATH=src python3.12 -m unittest discover -s tests/unit
PYTHONPATH=src python3.12 scripts/verify.py
```

Start with the [source specification](docs/sources/EN-05-demand-flexibility.md),
[model and accounting boundary](docs/references/model.md),
[commands](docs/references/commands.md), and [thesis](reports/thesis.md).
The public JSON interfaces are `estimate`, `compose`, `schedule` and `verify`.
All assets, participation, weather and event-days are invented T2 fixtures.
Simulation results establish behavior of the declared model only.

The delivery includes thermal demand, interruptible/noninterruptible jobs and
charging obligations. Charging is owned exclusively by this SDK in its exports;
a consumer must reject another export of the same physical control variable.
No real customer control, market qualification or capacity guarantee is implied.
No code redistribution license is assigned.
