# Workplace charging losses can precede the requests that expose them

On all **11 originally feasible days** that the event-aware scheduler
left incomplete, its executed prefix lost feasible recovery before
the last request arrived. The model using only arrived requests
detected the deficit later in all 11 cases, with a median delay of
**16.91 minutes**. The earlier-day reserve selector left six originally
feasible days incomplete. All six had an information delay, with a
median of **36.12 minutes** on those remaining cases.
[Asensio et al. archive](https://doi.org/10.7910/DVN/NFPQLW)

| Policy | Complete days | Complete with zero event charging | Originally feasible days missed | First loss during 09:00–11:00 | First loss after 11:00 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Event-aware, no reserve | 363 | 196 | 11 | 7 | 4 |
| Reserve selected from earlier days | 368 | 159 | 6 | 3 | 3 |
| Eager earliest deadline | 374 | 1 | 0 | 0 | 0 |

All three policies use the same 398 site-days, 6.6 kW session
limit, shorter deadlines and after-event headroom. Full-roster
recovery can serve 374 days at the start. On the other 24 days the
minimum total unavoidable shortfall is **34.74 kWh**. Eager charging
attains the initial minimum shortfall on every day. That service
result comes with just one complete day of zero event charging.

Across the originally feasible days the event-aware policy
missed, **3.11 kWh** were already impossible to recover by 11:00
out of **10.20 kWh** missed by day's end. With the selected reserve
the corresponding quantities were **1.29 kWh** and **8.18 kWh**.
The visibility-delay medians use different sets of failed days.
The comparison does not isolate a change in detection delay on a
fixed cohort.

The time bounds allow full knowledge of future requests after
each cut and hold the executed prefix fixed. Exact subset capacity
calculations include expired unmet obligations. A separate audit
integrates capacity at selected cuts and checks all subset
crossings between the bracketing times. The result applies to the
archived day replays with known-at-arrival energy and modeled window
ends. Actual driver departures and field recovery remain unverified.
[Frozen method](../../../../successors/workplace-ev-prefix-loss-v1/README.md) ·
[Exact aggregate results](../../../../successors/workplace-ev-prefix-loss-v1/results/study.json) ·
[Audit correction](../../../../successors/workplace-ev-prefix-loss-v1.0.1/README.md) ·
[Verification](workplace-ev-prefix-loss-verification.json)
