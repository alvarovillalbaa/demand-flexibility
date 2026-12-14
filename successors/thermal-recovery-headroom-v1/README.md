# Thermal recovery when feeder headroom can disappear

Keep the treatment through hour 20, the same service as baseline
in every hour, and the same thermal inventory at hour 44. On an
ordinary hour, heating electricity is limited to the planned cap.
When the feeder withdraws headroom, that hour is also limited to
the recorded baseline electrical draw. Up to the registered number
of hours may be restricted anywhere in the recovery. The controller
sees the current restriction before choosing its action. It receives
known weather and service paths but no advance notice of restrictions.

Write the hourly stock update as S' = retention × S + increment.
Both restriction modes have the same least heat and stock increment.
Their greatest increments depend on the authorized cap. A backward
stock interval contains the inventories that admit a causal policy
through the remaining hours. For each possible current restriction,
form the preimage of the next interval for the corresponding
remaining budget. Intersect the preimages with physical stock
bounds. At the terminal hour the interval is the target singleton.
Choosing the least admissible next stock gives a causal witness.

The upper endpoint depends only on the common minimum increment.
The lower endpoint is the maximum of future stock requirements.
A failing lower requirement can be traced to a contiguous interval,
a set of restricted hours, and either a zero stock floor or the
exact terminal target. Its forward stock gain must reach that floor
from the maximal feasible left stock, or from the fixed opening
stock for a cut starting at hour zero.

Within each equipment and baseline power band, a fixed tape's
weighted stock cut is affine in the planned cap. Solve the binding
cut exactly, retracing any new violation until the cap is feasible.
The independent audit instead enumerates intervals and subtracts
their largest weighted losses of headroom under the budget. It
checks the exact endpoints and replays registered witness paths
through the original plant.

This study applies to the three authored cases, one-hour commands,
and current-hour knowledge of headroom withdrawal. Forecast error,
field availability and actual compressor cycling are separate.
