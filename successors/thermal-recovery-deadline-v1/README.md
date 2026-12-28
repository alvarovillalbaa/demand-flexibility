# Electrical power needed to restore thermal inventory by a deadline

The [frozen offer](../thermal-offer-exchange-v1/README.md) returns
both arms to the initial state by hour 48. Here the treatment
through hour 20 stays fixed. For each deadline from hour 21 to 44,
match the baseline store and preserve the same zone target. Then
resume the archived baseline commands. Both histories use the same
known forcing from the EN-04 artifact.

Holding the zone target fixes useful heat per hour. With produced
heat `q` above this draw `h`, storage gains `eta_c*(q-h)`.
When `q<h`, the stored increment is `(q-h)/eta_d`. Old stock
retains the registered fraction. Each electrical allowance gives an
upper heat command after active auxiliaries and COP. The lower
command leaves no more discharge than the store rate or the useful
draw. The reachable store interval advances by the corresponding
minimum and maximum increments and intersects the physical bounds.

Compare a shared nonnegative addition to each baseline hourly
electrical command with a single absolute peak allowance. Power uses
piecewise-affine increments in either common cap. Find adjacent
breakpoints bracketing feasible recovery, then force each violated
stock interval to its exact root. A binding interval gives a lower
bound using full capacity at a preceding saturated boundary or
the actual opening stock, with decay applied to every increment.
Backward reconstruction chooses hourly commands attaining the bound.

The independent audit propagates minimum and maximum feasible stock
backward from the deadline. It also verifies the lower certificate
and replays all 48 hours with the pinned EN-05 plant verifier. Every
trajectory retains the frozen model's original scenario and
event commands. The studied scenario uses authored forcing.

Use `python3 -B run_recovery.py replay --freeze-sha256 SHA --study-sha256 SHA`
with the verification pins. Use `audit_recovery.py` with the same
flags for the independent proof.
