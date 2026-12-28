# Thermal recovery with a stock reserve and hourly feedback

Two controllers preserve all **72 minimum recovery power
thresholds** in the three synthetic EN-04 heat cases. Both take
a planning budget for the number of restricted hours and infer
whether a restriction bound the previous command from measured
stock. They receive neither the current cap nor advance notice.
Feeder restrictions may fall anywhere within the 24-hour recovery
window. The earlier full-power exclusions for 24 restricted hours
still apply in all three cases.
[Previous stock-maximizing controller](thermal-recovery-local-cap-findings.md)

The minimum-stock controller requests just enough to preserve the
reserve. The nominal-energy controller chooses a stock target from
a relaxed cost model using the known heat and COP trajectory and
the nominal cap. The same reserve constrains either command.

| Tape set | Controller | Less / equal / more electricity than stock maximization | Mean difference (kWh) | Range (kWh) |
|---|---|---:|---:|---:|
| 30 archived tapes | Minimum stock | 23 / 5 / 2 | −0.1134 | −0.3131 to +0.0444 |
| 30 archived tapes | Guarded nominal energy | 23 / 5 / 2 | −0.1228 | −0.3131 to +0.0444 |
| 75 one-hour-budget cases | Minimum stock | 66 / 0 / 9 | −0.1043 | −0.2251 to +0.0500 |
| 75 one-hour-budget cases | Guarded nominal energy | 65 / 0 / 10 | −0.1027 | −0.2221 to +0.0500 |

The one-hour-budget sweep covers each possible placement and
the empty tape for each heat case at its one-hour minimum cap.
It overlaps the archived tapes and is reported separately. The
worst gap to the full-preview convex lower bound on the archived
tapes falls from 2.1654 kWh under stock maximization to 1.8731 kWh
under guarded nominal energy. Five archived trajectories reach
that lower bound under the guarded rule. In the single-hour sweep,
the worst gap grows from 1.0247 to 1.0663 kWh. A positive gap
includes any slack in the relaxation and therefore bounds the
potential savings from knowing the restriction tape in advance.
[Exact results](../../../../successors/thermal-recovery-reserve-energy-v1/results/study.json)

The independent audit checked both endpoints of 21,600 viable
hour-and-budget stock bands. The guard inequalities extend
between the endpoints, which proves safety for all placements
within the registered budget. Independent forward cost accounting
checked 2,520 nominal choices. The two controllers completed
210 full plant replays including the state-aware late continuation.
Guarded energy costs depend on the modeled heat and COP. Exact
stock and local coordination are assumed, and delayed or noisy
stock measurements and field operation remain unverified.
[Frozen method](../../../../successors/thermal-recovery-reserve-energy-v1/README.md) ·
[Verification](thermal-recovery-reserve-energy-verification.json)
