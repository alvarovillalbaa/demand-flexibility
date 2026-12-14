# Minimum recovery peak for electrical energy parity

The [energy study](../thermal-recovery-energy-v1/README.md)
gives certified recovery-energy bounds at three exact peak caps.
This successor asks for the least cap that restores the baseline
thermal inventory while consuming at most its recovery electricity.
The same inverse is reported for the full 48-hour paired interval.
The event treatment prefix remains fixed and the commands after
inventory recovery are the baseline's.

The feasible schedules are nested in peak cap. A feasible path
within the electrical budget bounds the required cap from above.
A convex relaxation or complete branch cover above the budget
bounds it from below. Binary branching retains the hourly
auxiliary power discontinuity. A failed search within the split
limit retains an unresolved cap query.

Feasible starting paths may be combined in inventory coordinates.
The store increments vary affinely along a blend and each hour
restricts them to an interval under the queried cap. Heat and
literal power are then reconstructed from those increments.
Blending the electrical power values would miss the auxiliary
power jump, so every upper witness uses the original cost.

The auditor checks lower bounds with the independent backward
relaxation and checks feasible paths with the full producer plant.
The parent minimum physical peak and its energy proofs remain
bound inputs. Run run_parity.py with seal, then capture with the
printed freeze digest. Replay and audit take both digests.
