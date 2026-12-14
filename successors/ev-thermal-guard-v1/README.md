# Preserving event peak reductions with a chronological thermal guard

The [prior replay](../ev-thermal-carry-v1/README.md) demonstrated that
certificates for isolated repeated days can allow a subsequent day
to heat up. Both arms here require a daily thermal peak no higher
than the recorded chronological peak, and a closing state no higher
than the recorded closing state. They compare whole archived
schedules with mixtures of those schedules and the measured profile.

For a fixed retention the recorded state at each hourly endpoint
is affine in that day's opening state. The peak is the maximum of
those affine functions. Its breakpoints and interval edges suffice
to find how much each endpoint can rise while preserving the peak.
The closing constraint reduces the permitted difference at hour 24
to zero. The exact carried difference between paths is independent
of their common run opening. It modifies the next day's constraints.

The squared power along a mixture is a convex quadratic in its
fraction. From a nonpositive opening difference the recorded schedule
is always feasible. Each thermal inequality therefore limits the
upper fraction. The event peak itself is a convex piecewise-linear
function of the fraction, so the study finds the best feasible lattice
point and selects the best schedule for that day. The recorded
profile and each archived schedule share service and observed peak
ceilings, which their convex mixtures also preserve.

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run_guard.py replay --freeze-sha256 <recorded-pin>
python3.12 -B audit_guard.py --freeze-sha256 <recorded-pin>
```

[Protocol](protocol.json) · [Findings](../../docs/results/2026/11-26/ev-thermal-guard-findings.md) · [Verification](../../docs/results/2026/11-26/ev-thermal-guard-verification.json)
