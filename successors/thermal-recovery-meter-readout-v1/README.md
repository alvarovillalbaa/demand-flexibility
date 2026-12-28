# Recovery with a delivered-power meter and no interior stock readings

Use the three pinned EN-04 recovery plants, their inherited exact opening
stock, the 24-hour recovery window, and the same terminal stock band.
During recovery the controller receives no interior stock samples. It
receives a local reading of the achieved hourly power before the next
command. The reading has a symmetric error of at most `e` electrical
kW. Heat draw, storage parameters and the hourly caps follow the
synthetic tapes. Up to the specified number of hours can be restricted
to the baseline feeder limit, with no advance notice.

A command has two possible effects, its normal value and the value
after local clipping. If they give identical heat, the state update is
known and the controller conservatively retains the restriction budget.
Otherwise the two power reading bands must be disjoint for this
controller class. It requires the two power levels to differ by
strictly more than `2e`. Overlapping bands admit an ambiguous reading.
A disjoint reading identifies the exact heat input, then the known
plant advances the stock. Effective clipping decrements the budget.
At zero remaining restrictions the normal command is known to apply.

## Stock preimages and meter accuracy

For each hour and remaining restriction budget, propagate the union
of viable stock intervals backward. A common-output command needs a
feasible continuation at the same budget. A separating command needs
both a normal continuation at that budget and a clipped continuation
at one fewer restriction. The latter uses the fixed clipped increment.
The normal command ranges over the increments that satisfy the strict
electrical separation. Invert the monotone plant and retain the actual
idle-to-active power step at zero heat. The allowed command interval
can have an open lower endpoint. Projection and intersection preserve
open endpoints, so meeting the separation rule by equality cannot
create an attaining policy. The union gives the exact guarantee for
the class of controllers that decode every effective clip from the
power reading alone.

Exact stock feedback and the exact-meter case are compared on their
guarantees. Find the largest meter error on a 1 mW grid that preserves
each cap's exact-stock guarantee. Retain the immediately following
excluded radius and the continuous halfwidth bracket between them.
The tested meter radii are synthetic sensitivity inputs. A policy that
carries a set of possible stocks through ambiguous readings is outside
this comparison. Physical heat model error, missing power reports,
meter timing and calibration require separate evidence.
