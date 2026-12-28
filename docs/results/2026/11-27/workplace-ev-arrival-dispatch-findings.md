# Workplace EV dispatch with requests revealed on arrival

With windows shortened by 15 minutes and 25% extra recovery power after
11:00, arrival-only replanning served all sessions with zero charging
during 09:00–11:00 on **100 of 398 days at 3.3 kW per session** and
**196 of 398 at 6.6 kW**. The full-roster optima were 101 and 199.
Eager deadline-priority charging attained zero on zero and one day,
respectively. [Workplace archive](https://doi.org/10.7910/DVN/NFPQLW) ·
[Frozen method](../../../../successors/workplace-ev-arrival-dispatch-v1/README.md)

| Per-session cap, after-only headroom | Full-roster complete | Eager complete | Replan complete | Replan avoidable service failures |
| --- | ---: | ---: | ---: | ---: |
| 3.3 kW | 243 | 235 | 240 | 3 |
| 6.6 kW | 374 | 374 | 363 | 11 |

Every row uses 398 evaluated site-days and 15-minute earlier deadlines.
At 6.6 kW eager charging completes all 374 oracle-feasible days.
Replanning for a lower event cap misses 11 days the oracle could
serve. At 3.3 kW it misses three, compared with eight for eager
charging. In the after-only arm at 6.6 kW, unsupplied energy summed
across all evaluated days is 54.94 kWh for the replanner and 34.74 kWh
for eager charging. A lower event peak alone gives an incomplete
picture of service. [Aggregate case results](../../../../successors/workplace-ev-arrival-dispatch-v1/results/study.json)

Headroom after the event gives the replanner more zero-event,
fully served days than equal headroom before the event, by 22 days
at 3.3 kW and 67 at 6.6 kW in the shortened-window case. With the
original windows and after-only headroom, it achieves 150 and 224
zero-event successes. The original 414 days include one history-only
day for each of 16 sites. Every subsequent site-day uses the same
historical cap across policies and learns from prior dates only.
Those historical caps and the evaluated denominator differ from the
earlier per-day hindsight comparison. [Earlier deadline study](workplace-ev-deadline-reserve-findings.md)

The independent audit reconstructed the site roster and cap history,
computed exact subset bounds for the full-roster and arrival-time
comparators, and checked energy, availability and power for every
executed interval. It also repeated both controllers on truncated
arrival prefixes. Original session data and per-day traces remain
outside the repository. [Verification](workplace-ev-arrival-dispatch-verification.json)

The replay assumes that each session's energy and modeled closure
are known at arrival. Independent live requests, actual charging
equipment and site feeder limits remain unverified.
