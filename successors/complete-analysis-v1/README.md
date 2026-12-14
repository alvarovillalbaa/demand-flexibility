# Complete primary analysis v1

Active version: `en05-complete-analysis/1.0.1`.

This read-only successor checks the complete registered experiment matrix,
counterfactual/arm identity and paired service before H1 inference. Missing,
duplicate, erroneous, contradictory or nonfinite outcomes cannot produce a
smaller successful primary sample. It does not rerun the physical simulator.

Run from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=successors/complete-analysis-v1/src python3.12 -m complete_flex_analysis_v1
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=successors/complete-analysis-v1/src python3.12 -m unittest discover -s successors/complete-analysis-v1/tests
```

The first command verifies the unchanged original source/input bindings and
prints the current primary analysis. Exit 0 means the primary effect can be
reported, including a possible service failure with `target_met: false`.
Exit 1 means the primary estimate is denied; exit 2 means invalid source/input.
The reusable Python function is `analyze_primary(rows, cases, protocol)`.

The [retained intact result](results/v1.0.1/intact-analysis.json) reproduces the
old mean, interval and target exactly. The
[mutation results](results/v1.0.1/corrected-mutations.json) retain seven denied
diagnostics. To recompute and compare these write-once artifacts:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=successors/complete-analysis-v1/src python3.12 successors/complete-analysis-v1/audit.py successors/complete-analysis-v1/results/v1.0.1
```

The harness checks the explicit successor freeze before analysis. It refuses
different output bytes instead of overwriting prior outcomes. The
[initial history](history/1.0.0/manifest.json) preserves the first source/freeze,
results and the review finding corrected in 1.0.1.
Read the [scientific boundary and evidence](../../docs/references/complete-analysis-v1.md).
No installation, network access or other research repository is required.
