# Finite heat quanta and positive thermal recovery bands

Last updated: 2026-11-21

This new memoryless policy rounds held useful heat to a finite lattice and
clips it at a conservative common physical/electrical ceiling. It covers all
72source contracts,two cap roles and four heat quanta. Exact current forcing
is available only under the original information order. Interval reachability
covers all independent held forcing paths,not four sampled tapes.

Read the [protocol](protocol.json),[derivation](reference.md),
[source review](source-review.json),[source binding](source-binding.json) and
[freeze](freeze.json). The [study](results/study.json) preserves every role;
the [audit](results/audit.json) reconstructs complete per-quarter stream hashes
and checks finer extrema. [Findings](../../docs/results/2026/11-21/lattice-hold-findings.md)
distinguish this policy's certificates and refutations from all-controller
feasibility,energy savings and physical validation.

```sh
python3 -B -m unittest discover -s successors/lattice-hold-v1/tests
python3 -B successors/lattice-hold-v1/study.py replay --freeze-sha256 HASH --study-sha256 HASH
python3 -B successors/lattice-hold-v1/audit.py replay --freeze-sha256 HASH --study-sha256 HASH --audit-sha256 HASH
```

The prepared finite-policy capture remains unexecuted under its storage gate.
Its driver,policy,claims,source caps and earlier negative results stay intact.
No EN03admission,hardware control or operating authority is provided.
