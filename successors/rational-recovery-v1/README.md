# Rational commands and exact thermal recovery

The [protocol](protocol.json), [inputs](inputs.json) and [derivation](reference.md)
derive a controller-class result for held rational commands and durations.
Exact terminal recovery in the constant RC model forces the entire earlier
path to be an exact hold. Apply its information/heating/power consequences to
all 72 source contracts and 144 roles, retaining positive bands as not applicable.

The independent audit imports neither primary model nor study. Execution is
offline and standard-library only. First outputs are exclusive; frozen science
changes require a successor/deviation. Source intake is data-only and preserves
all source caps, bands, real-control certificates and original outcomes.

```sh
python3.11 -B study.py capture --freeze-sha256 FREEZE
python3.11 -B audit.py capture --freeze-sha256 FREEZE --study-sha256 STUDY
python3.11 -B study.py replay --freeze-sha256 FREEZE --study-sha256 STUDY
python3.11 -B audit.py replay --freeze-sha256 FREEZE --study-sha256 STUDY --audit-sha256 AUDIT
```

This is not the pending 576-slot finite-policy capture, delivery evidence,
positive-band feasibility, physical validation, energy savings or an actuator
implementation. The large experiment keeps its storage prerequisite.
