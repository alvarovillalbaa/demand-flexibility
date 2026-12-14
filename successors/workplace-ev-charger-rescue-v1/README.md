# Individual charger power after a missed workplace charging schedule

The [restored-window clock study](../workplace-ev-rescue-clock-v1.1/README.md)
fixes individual charger power at 6.6 kW. Here a uniform charger rate
can apply to all residual sessions after a chosen recovery cut.
Earlier delivery stays fixed. The restored end still lies within
each recorded connection. Three cuts cover event end, a fixed
15-minute delay, and the later of event end and the inferred warning.
[Published data](https://doi.org/10.7910/DVN/NFPQLW)

For any subset of unfinished jobs, the available energy in a slot
with m connected members and duration t is
`t × min(feeder cap, m × individual rate)`.
Summing across slots gives a continuous piecewise-affine resource
bound in the charger rate. The necessary rate for the subset is
the first point where that bound reaches its residual demand.
The maximum threshold across subsets is sufficient by the
job-to-slot max-flow cut conditions. Under an unlimited feeder
only the individual energy-to-time bounds matter.

An unfinished session without a remaining window is infeasible at
any rate. For a finite feeder, a subset can also exceed the cap
times the duration of its connected union. In that case even an
unlimited charger upgrade leaves an aggregate deficit.

The audit independently reconstructs executed prefixes and checks
exact attaining allocations. A deficient cut in the preceding
affine rate segment certifies minimality. At 6.6 kW all 96
aggregate recovery counts must match the pinned clock study.
The analysis assumes ideal interruptibility and full information
at recovery. The input archive does not measure post-intervention
charging behavior, compatibility with new rates or notice delivery.
