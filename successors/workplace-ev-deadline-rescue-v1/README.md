# Trading feeder headroom for connected time in workplace EV recovery

Keep the originally feasible missed days and each fixed charging prefix
from the [feeder recovery study](../workplace-ev-rescue-cap-v1/README.md).
Restore a common part of the 15 minutes subtracted from each observed
departure time, starting with an unchanged deadline. A charger still
supplies at most 6.6 kW. At the inherited post-event feeder cap and three
headroom alternatives, find the smallest number of seconds that allows
all remaining obligations to complete.
[Publisher archive](https://doi.org/10.7910/DVN/NFPQLW)

On each subset of unfinished sessions, integrate the smaller of shared
feeder power and their combined connected charging rate. Every deadline
moves at the same speed, so the subset capacity is affine between the
times when a moving deadline meets a fixed release. Invert each capacity
curve at that subset's outstanding energy. The largest required duration
is sharp by max-flow min-cut. At fixed restorations of 0, 5, 10 and 15
minutes, use the earlier exact cap inversion to calculate extra feeder
power. Compare each zero-restoration result with the earlier study.

The audit rebuilds the source roster and policy chronology. It verifies
the exact flow at the reported deadline and uses a deficient cut inside
the segment immediately below that deadline to prove minimality. A flow
still deficient at 15 minutes rules out the declared range. Results use
whole-roster hindsight after each cut. Only aggregates are retained.

With the pinned publisher CSV supplied outside the repository, run
`python3.12 -B run_deadline.py seal`, then `capture --csv PATH
--freeze-sha256 PIN` once. Recompute with `replay` and both pins, and run
`audit_deadline.py --csv PATH --freeze-sha256 PIN --study-sha256 HASH`.
