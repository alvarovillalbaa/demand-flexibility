# Daily thermal peaks for the hourly retention repair

The archived charging repair protects both the closing state and
the daily peak on all **95 complete CoSSMic days** for any shared
retention sequence in **0.625–0.875 per hour**. The previous
same-hour comparison covered 93 days. These two successor
versions resolve the remaining days while keeping the same
charging fractions, state openings, hourly uncertainty and carry
between complete dates. The repair retains 4.348% of the reference
electrical event reduction, averaging 3.166 W over 73 charging
days. [Hourly closing findings](ev-hourly-retention-findings.md)

| Date | Power input for proxy | Worst alternative minus recorded daily peak (kW²) |
| --- | --- | ---: |
| 2016-08-13 | Gross | [−0.257308, −0.071635] |
| 2016-08-13 | Signed net | ≈ −0.005364193, exact in rational arithmetic |
| 2016-08-30 | Gross | ≈ −0.000149079, exact in rational arithmetic |
| 2016-08-30 | Signed net | [−0.000646, −0.000403] |

Ranges are rounded outward. Each lower endpoint comes from a single
feasible history with the same opening and coefficients for the
recorded and alternative states. Each upper endpoint covers all
admissible histories. A peak includes the day opening and all
24 hourly closing states.

The first successor bounds each alternative state against one
recorded hour at a time. It independently certifies three of the
four date and power comparisons. In the remaining case, the
alternative state at hour index 14 has a positive ceiling of
0.199556 kW² under that comparison. This was an inconclusive
ceiling. The first attempt and witness are preserved.
[Fixed comparators](../../../../successors/ev-hourly-peak-v1/README.md) ·
[First results](../../../../successors/ev-hourly-peak-v1/results/study.json)

The refinement conditions on the jointly reachable recorded
and alternative states at hour 14. The least recorded
continuation determines a lower bound on its remaining peak.
The recorded maximum from hour 14 onward forces the alternative hour at
least 0.647702 kW² below the recorded daily peak across the
whole domain. Another alternative hour controls the remaining
daily ceiling. A retained witness attains that ceiling at
hour index 15, giving the exact −0.005364193 kW² worst
daily difference before display rounding.
[Joint floor](../../../../successors/ev-hourly-peak-floor-v1/README.md) ·
[Exact results](../../../../successors/ev-hourly-peak-floor-v1/results/study.json)

The input is measured household load and generation from
CoSSMic. Charging alternatives and the squared-power thermal
state are modeled. The retention interval is an assumption
for sensitivity analysis. Actual transformer temperatures and
transfer to other equipment remain open.
[Open Power System Data, Household Data v2020-04-15](https://data.open-power-system-data.org/household_data/2020-04-15) ·
[Verification](ev-hourly-peak-verification.json)
