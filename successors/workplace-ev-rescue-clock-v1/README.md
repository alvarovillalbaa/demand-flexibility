# Last feasible recovery time for an executed charging prefix

Use the [deadline rescue cohorts](../workplace-ev-deadline-rescue-v1/README.md)
and the same 0, 5, 10 and 15 minute restorations and feeder limits.
Keep the completed part of the event-aware or selected-reserve
schedule through the recovery cut. For every originally feasible
miss, find the last cut at which the full roster can still be served.
The recovery calculation can use the full roster. The studied warning
is the first inferred deficit among arrived sessions, floored at 11:00.
[Workplace charging records](https://doi.org/10.7910/DVN/NFPQLW)

For a session subset, available future work equals the integral of
`min(feeder cap, connected count × individual rate)` over the restored
windows. Its residual obligation is the requested work less the
executed prefix. The difference between available and required work
is affine between the executed changes, arrivals and restored ends.
Its derivative is executed subset power minus available subset power.
It is nonpositive after 11:00 at the registered feeder limits. The
network cut criterion requires a nonnegative difference for every
subset. Find the first crossing into a strictly negative difference
and intersect it with the first original shortened deadline that
expires with remaining work. A deadline expiry excludes that exact
instant, even if restoring the deadline would create a usable window.

The audit checks attaining flows and obtains strict parametric cut
certificates on the next affine interval. It uses independent record
grouping, cap reconstruction and warning calculation, and verifies both
of the earlier cut counts in every resource arm. Persist aggregates
only. The dataset supplies recorded session windows and delivered
energy. The restored deadlines, feeder limits and ideal scheduling
are modeled. Actual request visibility and field recovery remain open.

Run `run_clock.py seal`, `capture` and `replay` with the pinned source
and result hashes where required. Run `audit_clock.py` with both pins
and the same temporarily staged source CSV.
