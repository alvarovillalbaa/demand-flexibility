# Squared-load scheduling under fixed electrical ceilings

Keep the observed charging energy, inferred session availability
and all three electrical ceilings of the earlier post-event guarded
EV schedules. Within those constraints, minimize squared hourly
gross demand or squared signed hourly net grid power. Evaluate
both optima and three fixed convex blends. [Household source](https://data.open-power-system-data.org/household_data/2020-04-15)

In each disjoint session, the only coupled requirement is energy.
The unique quadratic minimizer raises the lowest base loads toward
a shared level, clipping each addition between zero and its cap.
Exactly conserving session energy identifies the level by a
piecewise-linear inversion. Ordering marginal costs provides a
separate optimality check.

Squared load is the long-memory limit of the earlier periodic
thermal proxy. The study also tests its peak throughout the
continuous retention range for both demand definitions. Selection
uses only jointly certified schedules and keeps cases for which
none of the tested schedules qualifies. This is hindsight on an
authored thermal proxy with observed household inputs.

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B study.py replay --freeze-sha256 <recorded-pin>
python3.12 -B verify_study.py
```

[Protocol](protocol.json) ·
[Findings](../../docs/results/2026/11-26/ev-squared-load-findings.md) ·
[Verification](../../docs/results/2026/11-26/ev-squared-load-verification.json)
