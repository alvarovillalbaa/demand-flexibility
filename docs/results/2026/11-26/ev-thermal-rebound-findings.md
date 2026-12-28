# Thermal memory after peak-constrained EV charging shifts

With two extra hours of modeled charging availability, nine of
73 CoSSMic charging days have a higher peak in the periodic gross-load
thermal proxy for some hourly retention value. All nine keep the same
or a lower daily electrical peak. For the other 64 days, the
combined proofs certify nonincrease across the full retention range.
The schedules preserve the recorded EV charging energy and the
daily, event and post-event electrical peak ceilings.
[Household meter source](https://data.open-power-system-data.org/household_data/2020-04-15)

| Additional availability | Power boundary | Days with a certified increase at some retention | Days certified nonincreasing throughout |
|---:|---|---:|---:|
| 0 h | Gross demand | 5 | 68 |
| 0 h | Signed net grid demand | 3 | 70 |
| 2 h | Gross demand | 9 | 64 |
| 2 h | Signed net grid demand | 9 | 64 |
| 6 h | Gross demand | 9 | 64 |
| 6 h | Signed net grid demand | 9 | 64 |

At two hours, seven of the nine raise days are shared between
boundaries. The nine net-load increases also occur with a preserved
or lower maximum absolute net electrical demand. Holding 75% of
the proxy state each hour produces increases in five gross-load days
and two net-load days. Under gross demand, the largest increase at
that retention is **0.573 kW²**, from 1.824 to 2.397 kW². On that
day the evening peak falls from 1.939 to 0.996 kW while the daily
peak stays at 2.472 kW.

## Continuous comparison

The model uses squared hourly power as its source and closes its
state over one repeated day. With zero memory, the peak is the
largest squared hourly power. In the long-memory limit it equals
mean squared power. With intermediate memory, the peak also
depends on the order and proximity of loads.

Each periodic endpoint is a polynomial in hourly retention divided
by a common positive factor. The first study certifies signs with
exact Bernstein inequalities and retains gaps in the transition
intervals. Nine day-boundary-extension roles were initially unresolved.
The frozen supplementary proof resolves all nine by allowing each
candidate endpoint a different dominating baseline endpoint. Its
15 previously open intervals close at the original resolution.
Some transition intervals remain open in days that already have a
confirmed increase. The evidence establishes the day-level existence
or nonincrease comparisons.

The unit kW² is a proxy scale. Calculations use nominal hourly
means, fixed EV service, and unchanged measured PV in the net
boundary. Actual winding and oil temperatures depend on current,
ambient conditions, the equipment and its thermal history.
Hourly averages also leave within-hour current variation open.
[Transformer thermal modeling context](https://www.nrel.gov/docs/fy11osti/48827.pdf)

[Protocol](../../../../successors/ev-thermal-rebound-v1/protocol.json) ·
[First results](../../../../successors/ev-thermal-rebound-v1/results/study.json) ·
[Supplementary proof](../../../../successors/ev-thermal-rebound-v1/results/refinement.json) ·
[Verification](ev-thermal-rebound-verification.json)
