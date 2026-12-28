# Exact feeder headroom for recovering workplace EV service

Keep the [prefix-loss study](../workplace-ev-prefix-loss-v1/README.md)
with 398 scored site-days, the 6.6 kW session limit, windows shortened
by 15 minutes and the inherited after-event headroom. Study the
event-aware scheduler and the reserve selected from earlier dates.
For each policy, select the originally feasible days that its
executed schedule left incomplete. [Asensio et al. archive](https://doi.org/10.7910/DVN/NFPQLW)

Freeze the delivered charge at 11:00, then in a separate arm
freeze it at the later of 11:00 and the first arrived-request
deficit. The deficit timestamp is the infimum of positive loss
from the previous study. At each cut, grant the remaining
controller the entire day's request roster. Its only new capacity
is a constant increase to the inherited post-event feeder limit.
Existing per-session rates, release times and deadlines apply.

For each subset of unfinished sessions, integrate the smaller of
the feeder ceiling and their simultaneous per-session power. As
the ceiling rises, the resulting piecewise-linear capacity has
breakpoints at multiples of the per-session rate. Invert it
exactly against the residual energy. The maximum required ceiling
over subsets is sharp by max-flow min-cut. If a single session
needs more energy than its remaining window allows at 6.6 kW,
even an unlimited feeder leaves a shortfall.

The independent audit uses exact flow cuts. Starting at the
inherited feeder cap, a deficient cut gives a new necessary cap.
The first feasible flow attains the minimum because each increase
is a lower bound. A deficient cut with no cap-sensitive duration
proves an unrecoverable individual obligation.

Keep only aggregate counts and watt statistics, including the
recovery counts at the inherited cap, at 25% and 50% extra cap,
and with unlimited feeder headroom. Preserve the size of the
matched originally feasible missed cohorts. Recovery is a
retrospective upper bound with full-roster knowledge, unchanged
deadlines and ideal interruptible charging.
