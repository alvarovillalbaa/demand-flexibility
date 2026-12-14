# EV thermal guard between retention anchors

The partial schedules selected at seven retention values allow a higher
closing state on **six of 95** complete days somewhere between the
anchors. The daily thermal peak increases on **four of 95** days.
All four peak increases occur on later dates with unchanged charging.
The preceding day's excess survives in the chronological state.

On March 9, 2016, a retention of **3/8** gives the signed net grid
closing proxy an exact increase of about **0.0000803 kW²**. The next
day still has a positive peak difference at that retention, about
**8.73 × 10⁻¹¹ kW²** at a common run opening of zero. These
values establish a failure of strict modeled nonincrease.
The proxy has no measured temperature conversion.
[Seven-anchor comparator](ev-thermal-guard-findings.md)

| Policy | Complete days with a higher closing state | Complete days with a higher daily peak | Charging days with lower event peak | Mean event reduction across 73 charging days | Fraction of electrical reference benefit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Parent whole schedules | 0 | 0 | 1 | 0.014 W | 0.019% |
| Parent partial schedules | 6 | 4 | 3 | 6.559 W | 9.008% |
| Repaired partial schedules | 0 | 0 | 2 | 2.065 W | 2.837% |

The percentages compare summed event relief to the same post-event
electrical reference, whose mean reduction is 72.808 W.

## Retained blend fractions

| Date | Parent fraction | Certified fraction | Retained event reduction | Reason the next fraction is refused |
| --- | ---: | ---: | ---: | --- |
| 2016-03-09 | 0.387 | 0.234 | 149.760 W | At 0.235, net closing rises at retention 13/32 |
| 2016-08-13 | 0.244 | 0 | 0 W | At 0.001, net closing rises at retention 1/8 |
| 2016-08-30 | 1 | 1 | 1 W | Retains the full parent schedule |

These are exact maxima on the respective inherited directions and
fraction lattice, with the repaired chronological opening preserved.
At fixed retention and opening, the quadratic thermal constraints
are convex in the fraction. The immediate succeeding counterexample
therefore rules out every larger fraction up to the inherited limit.
The repair gives a peak and closing certificate for both gross and
signed net power throughout every admitted run. [Protocol](../../../../successors/ev-thermal-retention-v1/protocol.json) ·
[Exact witnesses and certified cells](../../../../successors/ev-thermal-retention-v1/results/study.json)

## Certificate and source

After factoring out `1 − a` from the chronological heat difference,
the closing comparison is polynomial in retention `a`. Nonpositive
Bernstein coefficients certify closed subintervals. For the peak,
each covered retention and opening rectangle assigns a recorded
hour to bound each alternative state. The normalized comparison
is affine in the run-opening state, so checking both opening faces
certifies the entire rectangle. The independent auditor reconstructs
the CoSSMic meter chronology and checks the exact scalar
counterexamples by direct hourly propagation.

Retention is a fixed unknown parameter over each run, and each
run restarts after a data gap. The repair stays on the three
archived partial-schedule directions. Wider rescheduling options,
time-varying retention and measured transformer response remain open.
[CoSSMic household data](https://data.open-power-system-data.org/household_data/2020-04-15) ·
[Verification](ev-thermal-retention-verification.json)
