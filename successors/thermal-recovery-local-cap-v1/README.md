# Thermal recovery without feeder announcements

This study uses the matched EN-04 heating cases, event dispatch, 24-hour
recovery window, terminal tolerance and allowed feeder caps of the
[verified headroom study](../../docs/results/2026/12-02/thermal-recovery-headroom-findings.md).
The supervisory controller reads exact stock at the start of each hour and
has the nominal cap and archived heat demand and COP path. The local plant
has the actual cap and can coordinate the heat pump and store. The supervisor
receives no restriction status, delivered-power report or count of restrictions.

For each hour let `U[t+1]` be the largest end stock from which the remaining
minimum heat commands can still reach the deadline band from above. Request
the largest heat command under the nominal cap that leaves stock at or below
`U[t+1]`. Local enforcement clips that request to the actual cap. With retained
stock `r x` and the largest stock increment `c[t]` under the actual cap,
the next stock is `min(U[t+1], r x + c[t])`. The minimum heat command remains
available under either cap. The transition is nondecreasing in `x` and
attains the highest viable stock for that step. Therefore it dominates any
feasible path on the same restriction tape, including an informed controller's
path. It protects the upper stock bound with every command and reaches the
deadline whenever the dominated path reaches its lower bound.

Forward minima over restriction counts test every prefix, including those
of the three full-power exclusions. An independent interval calculation
unrolls the clipping recurrence and applies the largest weighted power losses
within each interval. Both methods use exact rational stock arithmetic.
The auditor also checks the archived witness placements through hour 48,
with state-dependent discharge after recovery. The matched electricity
comparison is descriptive for those tapes and policies. Exact hourly stock,
instant local enforcement, continuous commands and the known forcing path
are assumptions of the synthetic study.
