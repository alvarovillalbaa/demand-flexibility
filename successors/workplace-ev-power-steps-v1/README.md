# Workplace EV recovery with discrete charging powers

The [charger-rate study](../workplace-ev-charger-rescue-v1/README.md)
used smoothly variable power to recover missed charging obligations.
This successor compares that control with uniform steps of 100, 200,
500, 1,000 and 6,600 W on the same prefixes. Each port can take zero
or an integer multiple of the step up to its named 6,600 W rating.
The feeder limit applies instantaneously. At 6,600 W a port is either
off or at its full rating.

For a step \(q>0\), use effective continuous port and feeder limits
\(q\lfloor R/q\rfloor\) and \(q\lfloor C/q\rfloor\). The unlimited
feeder arm rounds only the port. Within any interval of unchanged
availability, normalize power by \(q\). The feasible average region
is a box with integer upper endpoints intersected by an integer
total limit. Every vertex is integer. Two fractional coordinates
can be perturbed in opposite directions. A single fractional
coordinate can be perturbed if the total has slack, and cannot
exist at the binding integer total with the other coordinates
integer. A feasible average is therefore a time mixture of
admissible instantaneous allocations. Interval lengths and energy
obligations retain their original resolution.

The primary computation uses exact subset bounds. The audit
reconstructs the training feeder, controller decisions and prefix
delivery independently and uses exact interval flows. It also
enumerates small discrete dispatch sets to compare every subset's
attainable instantaneous power with the rounded continuous region.
Paired losses are checked with feeder rounding alone and port
rounding alone. Only summed counts survive the study.

The model assumes arbitrary switching, independent available
ports, fixed obligation and restored windows, and full knowledge
of the residual roster at intervention. Feeder headroom represents
the EV allocation. Minimum dwell, ramping, taper and actual
equipment behavior require separate evidence.
