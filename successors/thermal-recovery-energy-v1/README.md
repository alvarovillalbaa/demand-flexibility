# Minimum electrical energy during thermal recovery

The inherited study minimized peak power subject to matching baseline
thermal inventory 24 hours after the event. This successor minimizes
total recovery electricity at that same minimum peak and at 125% and
150% of the minimum. The treatment prefix and hourly heat service
stay fixed. The model admits hourly heat-pump modulation and retains
the pump and fan electricity when the unit is on.

The hourly action cost is piecewise linear in the change in store
inventory after standing loss. It has a discontinuity at zero
production because the pump and fan turn off. A lower convex
envelope permits a rigorous relaxation. Assigning an hour to the
off or on branch removes that relaxation gap for the hour. The on
branch includes its positive-production limit at zero heat as a
closed endpoint and charges the on cost there.

For each assignment, convex value functions propagate forward in
inventory. Retention rescales the preceding inventory. The minimum
cost for a sum of the retained inventory and the current increment
is obtained by combining segments in increasing marginal-cost
order. Clipping to store capacity and testing the specified deadline
state give an exact relaxation bound. Recorded schedules use literal
off/on power and therefore bound the true optimum from above.

The separate auditor propagates convex functions backward using hulls
of pairwise vertex sums. It checks the complete on/off partition and
replays each best full 48-hour schedule through the independent plant.

Run `run_energy.py seal` before `capture`. Use the printed freeze digest
for capture and pass both the freeze and study digests to `replay` and
`audit`.
