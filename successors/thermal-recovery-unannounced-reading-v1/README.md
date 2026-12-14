# Thermal recovery during an unannounced missing reading

The [announced-gap study](../thermal-recovery-missing-reading-v1/README.md)
can adapt its command before the missing reading. Here the
same first command must admit two continuations until the
outage occurs. A fresh next reading must leave the plant in
a stock interval from which an outage may still occur later.
An absent next reading must admit a second command chosen
without seeing the intervening stock or whether clipping
occurred. Once measurements resume, the fresh-reading
reserve recursion applies.

At each hour and remaining restriction count, intersect the
normal and clipped next-stock constraints with the two-hour
gap constraints. Each clipped transition has a minimum of
the requested and restricted increments. For a lower bound,
enforce all affine branches of that minimum. For an upper
bound, it suffices to check no clipping, since clipping can
only reduce stock and the upper bound after the gap is
shared by all remaining counts. Eliminate the two requested
increments with their individual intervals and the interval
for their retention-weighted sum. The exact stock preimage
is an interval or empty. The audit reconstructs the
inequalities separately and eliminates both commands by
Fourier–Motzkin elimination.

Feasibility is monotone in the nominal cap because raising
it preserves all previously available requests and their
realizations under the same baseline restrictions. Each
reported finite upper endpoint reaches hourly service and
the original terminal band for every admissible tape. The
study compares that endpoint with the exact or enclosed
announced minimum. The plant and all source observations
come from the earlier synthetic artifact exchange.
