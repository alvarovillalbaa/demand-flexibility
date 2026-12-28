# Reserving recovery power trades event flexibility for service

At **6.6 kW per session**, with windows shortened by 15 minutes and 25%
extra power after 11:00, a recovery reserve selected from earlier
days completed service on **368 of 398 days**, up from 363 without a
reserve. It recovered five of the 11 service failures that could be
avoided with full knowledge of arrivals. Complete days with no
09:00–11:00 charging fell from **196 to 159**. Every previously
completed day remained complete in this comparison.
[Workplace archive](https://doi.org/10.7910/DVN/NFPQLW) ·
[Frozen method](../../../../successors/workplace-ev-recovery-guard-v1/README.md)

| Planning reserve before 11:00 | Complete days | Complete days with zero event charging | Avoidable incomplete days | Total unsupplied energy |
| --- | ---: | ---: | ---: | ---: |
| 0% | 363 | 196 | 11 | 54.94 kWh |
| 5% | 363 | 187 | 11 | 54.52 kWh |
| 10% | 364 | 180 | 10 | 54.12 kWh |
| 20% | 365 | 144 | 9 | 53.30 kWh |
| 30% | 367 | 115 | 7 | 51.81 kWh |
| 50% | 368 | 66 | 6 | 48.18 kWh |
| Selected from earlier dates | 368 | 159 | 6 | 52.71 kWh |

Each row uses the same 398 site-days and physical caps. Full-roster
optimization can serve all sessions on 374 days and can do so with
zero event charging on 199 days. The reserve is a planning target
that relaxes whenever the visible sessions require more recovery
power. The controller releases the reserve at 11:00. The earlier-day
selection preserved 93 more zero-event successes than the fixed 50%
target while reaching the same number of complete days. The fixed
50% target left less total energy unsupplied.
[Exact aggregate outcomes](../../../../successors/workplace-ev-recovery-guard-v1/results/study.json) ·
[Full-roster and unguarded comparison](workplace-ev-arrival-dispatch-findings.md)

At 3.3 kW, with the same shorter windows and after-event headroom, the
earlier-day policy still completes 240 days. Its zero-event successes
fall from 100 to 99. With uniform caps instead, that policy recovers
eight complete days at 3.3 kW and ten at 6.6 kW, while losing 11 and
44 zero-event successes. The benefit varies with the cap placement and
the charger rate.

The audit checked independent subset bounds at the planning steps,
individual and shared cap compliance, energy delivered, and the effects
of truncating future arrivals. All comparisons replay the same source
and known-at-arrival energy and modeled deadlines. The recorded window
ends stand in for departures. Actual request uncertainty, physical feeder
limits and live dispatch remain unverified.
[Verification](workplace-ev-recovery-guard-verification.json)
