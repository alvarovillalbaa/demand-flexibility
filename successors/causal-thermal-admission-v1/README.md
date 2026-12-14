# Causal thermal admission v1

EN05 consumes the immutable continuous-zone EN04 source as a stateful mathematical capability. It compares current-forcing observation with useful heat committed before current forcing, either during the event or throughout the horizon. Current starting state remains observed in every mode. No parent model is imported or modified.

Read the [source contract](source-contract.json), [72-case matrix](matrix.json), [protocol](protocol.json) and [derivation](reference.md). Six reused authored forcing cases cross three information modes and four explicit recovery bands. Zero halfwidth retains the exact parent checkpoints; positive halfwidth changes the service contract. All alternatives refer to the same hypothetical physical asset/control group and cannot be added as independent capacity.

Inward/outward continuous-state kernels retain feasibility, infeasibility and unresolved outcomes. Common useful heat requires a next-state width sufficient for all current forcing realizations. Apply that gate recursively in the declared mode. Event-only commitment preserves recovery recourse; a global commitment obstruction cannot be silently transferred to it.

The public `heat_window(solution,index,T,observed_current=None)` exposes conditional mathematical heat intervals and symbolic formulas. It checks information order and source context, distinguishes finite inner windows from numerical/symbolic singleton limits, and emits no device command. An upper electric cap is not a freely selectable electrical-power interval. Post-observation HP/backup sharing at fixed electricity is a different allocation contract, excluded here.

Runtime is offline and Python standard library only. From the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=successors/causal-thermal-admission-v1 python3.12 -B -m unittest discover -s successors/causal-thermal-admission-v1/tests
PYTHONDONTWRITEBYTECODE=1 python3.12 -B successors/causal-thermal-admission-v1/study.py --self-test
PYTHONDONTWRITEBYTECODE=1 python3.12 -B successors/causal-thermal-admission-v1/independent_check.py --self-test
# First capture follows the externally recorded nine-file freeze:
PYTHONDONTWRITEBYTECODE=1 python3.12 -B successors/causal-thermal-admission-v1/study.py --capture --source-root ../thermal-efficiency --freeze-sha256 SHA256
PYTHONDONTWRITEBYTECODE=1 python3.12 -B successors/causal-thermal-admission-v1/study.py --check --source-root ../thermal-efficiency --freeze-sha256 SHA256
PYTHONDONTWRITEBYTECODE=1 python3.12 -B successors/causal-thermal-admission-v1/independent_check.py --capture --source-root ../thermal-efficiency --freeze-sha256 SHA256 --study-sha256 COMPRESSED_STUDY_SHA256
PYTHONDONTWRITEBYTECODE=1 python3.12 -B successors/causal-thermal-admission-v1/independent_check.py --check --source-root ../thermal-efficiency --freeze-sha256 SHA256 --study-sha256 COMPRESSED_STUDY_SHA256
```

First results use deterministic gzip with every scheduled case retained. Independent reconstruction and the six original exact-service parity rows remain separate from source integrity and physical qualification. Original EN05 studies, historical receipts, legacy offers and EN04 frozen outcomes remain unchanged. No new whole-horizon finite execution, energy saving, empirical confirmation, source export, installation, publication or EN03 dispatch is implied.
