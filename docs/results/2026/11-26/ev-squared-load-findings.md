# Avoiding the thermal rebound of peak-constrained EV schedules

With two additional hours of modeled charging availability, **72 of
73 CoSSMic days** admit a schedule with no increase in either the gross
or signed net thermal proxy throughout the full hourly retention range.
The inherited schedule qualified on 62 days. The exact squared-load
optima, fixed blends and inherited schedule qualify on 71 days.
A targeted weighted thermal solve recovers one additional day.
All comparisons retain each session's AC energy and the inherited
day, event and post-event gross electrical ceilings.
[Household data release](https://data.open-power-system-data.org/household_data/2020-04-15)

| Added availability | Inherited joint certificates | After fixed blends and selection | After residual search | Incompatible under the held ceilings | Still unresolved |
|---:|---:|---:|---:|---:|---:|
| 0 h | 67 | 71 | 71 | 1 | 1 |
| 2 h | 62 | 71 | 72 | 1 | 0 |
| 6 h | 62 | 70 | 71 | 1 | 1 |

The remaining two-hour case has a necessary lower bound approximately
**5.85 × 10⁻¹¹ kW²** above the observed proxy maximum at hourly retention
one-half. The bound is exact on the archived counter increments and
the repeated-day model. Its magnitude has no measurement-scale
interpretation. Varying the electrical ceilings is outside this
comparison.

The joint selection moves more charging within the available
windows. On the same 72 two-hour days, the total energy reassigned
to different hours rises from 9.531 to 67.472 kWh. This volume is half
the sum of absolute changes from the recorded hourly charging.
Every session retains its recorded total energy.

## What each optimization establishes

The squared-load optimum minimizes the sum of `(b + x)^2` over
the hourly charge allocations `x` and fixed background `b`.
Within a session, each unconstrained hour reaches the same
marginal level and hours at their bounds cannot improve by
transferring charge to an eligible hour. The exact solution
optimizes the long-memory limit. At the two-hour setting, the
gross optimum alone qualifies jointly on 24 days and the net
optimum alone on 40. Joint screening across the whole retention
range is what distinguishes the selected schedules.

For the seven initially uncovered extension-day roles, each
observed violation supplies a necessary endpoint cap at a
specified retention and boundary. Minimizing an individual
or weighted pair of these quadratic violations gives a lower
bound for the fixed electrical feasible set. A positive minimum
rules out an all-retention schedule under those ceilings.
Other minimizers provide candidate schedules for continuous
verification. The residual search proves three incompatibilities,
finds two additional schedules and preserves two unresolved roles.

The audit independently verifies all 438 quadratic optima and
1,095 blends against the source meters and inherited constraints.
Separate polynomial and recurrence checks reproduce 1,574
distinct thermal comparisons. The proxy uses squared hourly
power, a repeated-day state and previously observed loads.
Feeder current, ambient temperature, and response under future
charging remain open. [Transformer thermal context](https://www.nrel.gov/docs/fy11osti/48827.pdf)

[Protocol](../../../../successors/ev-squared-load-v1/protocol.json) ·
[Fixed comparison](../../../../successors/ev-squared-load-v1/results/study.json) ·
[Residual certificates](../../../../successors/ev-squared-load-v1/results/residual.json) ·
[Verification](ev-squared-load-verification.json)
