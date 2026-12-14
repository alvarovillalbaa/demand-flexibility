# Thermal carry across observed charging days

The [squared-load study](../ev-squared-load-v1/README.md) certifies
the effect of repeating each day in isolation. This version tests
the original electrical schedules and the selected periodic
certificates on the observed order. Complete days with no schedule
change still carry the preceding thermal state. An incomplete day
breaks the run. The recorded and shifted paths start each run from
the same unspecified state in a declared interval.

At fixed hourly retention, each hourly endpoint is affine in that
run's initial state. The peak over a UTC day is the maximum of its
25 affine functions, including the day opening. The difference of
two such peaks is piecewise affine. Its extrema occur at the interval
ends or where the active endpoint changes in either peak. The analysis
computes those extrema exactly. The exported decimal grid rounds the
bounds outward. An independent audit uses a different hull traversal.

This gives a conditional guarantee at each registered retention for
the complete interval of common opening states. Actual thermal
parameters, missing hours and chronological operation on a real
feeder remain open.

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run_carry.py replay --freeze-sha256 <recorded-pin>
python3.12 -B audit_carry.py --freeze-sha256 <recorded-pin>
```

[Protocol](protocol.json) · [Findings](../../docs/results/2026/11-26/ev-thermal-carry-findings.md) · [Verification](../../docs/results/2026/11-26/ev-thermal-carry-verification.json)
