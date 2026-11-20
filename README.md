# demand-flexibility

<!-- project-family:start -->
> **Project family:** [Engineering Research](https://github.com/alvarovillalbaa#engineering-research) · **Area:** Energy
<!-- project-family:end -->

Last updated: 2026-11-04

EN-05: offline, service-constrained demand-flexibility SDK and synthetic
counterfactual benchmark. Python 3.11+; standard library only.

Current publication and proof limits: [release status](docs/release-status.json).
Integrated in [PR #1](https://github.com/alvarovillalbaa/demand-flexibility/pull/1).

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
The main study retains 1920 runs on 60 event-days. It demonstrates load shifting
in its invented model; total-horizon energy is conserved, and late departures
can still prevent service completion. Correlation-aware calibration remains
inconclusive under the declared paired uncertainty test.
No real customer control, market qualification or capacity guarantee is implied.
No code redistribution license is assigned.
