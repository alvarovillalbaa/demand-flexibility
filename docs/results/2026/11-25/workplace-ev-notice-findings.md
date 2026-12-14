# Event charging requirements under known session windows

For an authored 09:00–11:00 event, a zero charging peak was possible on
**163 of 414 modeled site-days at 3.3 kW per session** and **284 at 6.6 kW**.
The zero-peak counts are identical with maximum feasible precharging and
when the event schedule has to accommodate any service-feasible remaining
energy at the event's start. The required cap still increased in 47 and 41
site-days respectively when allowing the worst start state.
[Protocol](../../../../successors/workplace-ev-notice-v1/protocol.json) ·
[Recorded workplace sessions](https://doi.org/10.7910/DVN/NFPQLW)

| Rate per session | Start condition | Zero-peak site-days | Median required cap (kW) | 90th percentile required cap (kW) |
|---:|---|---:|---:|---:|
| 3.3 kW | Greatest feasible precharge | 163 | 1.170 | 3.203 |
| 3.3 kW | All service-feasible start states | 163 | 1.180 | 3.220 |
| 6.6 kW | Greatest feasible precharge | 284 | 0.000 | 2.905 |
| 6.6 kW | All service-feasible start states | 284 | 0.000 | 2.908 |

The largest paired increase in required cap was 609 W at 3.3 kW and
754 W at 6.6 kW. With greatest precharge, the minimum event peak
exceeded the two-hour average of mandatory energy on 219 of 251
positive-peak site-days at 3.3 kW and 98 of 130 at 6.6 kW. The event
average hides tighter arrival or departure intervals in those cases.
Precharging changes the remaining obligation within the same windows.
[Aggregate results](../../../../successors/workplace-ev-notice-v1/results/study.json)

The common cohort uses 500 positive-energy sessions overlapping the
event and feasible under both rates. Of the other published rows,
2,631 met the common rate and fell outside the event, 194 required
more than 3.3 kW across the full recorded window, 55 had zero energy
and 15 crossed midnight. This keeps the cap comparison on the same
414 site-days and retains the exclusions from all 3,395 source rows.
Dates and locations were used only for grouping in memory.
[Source identity and license](../../../../successors/workplace-ev-notice-v1/source.json)

The study checks 762 strictly positive caps with a feasible allocation
and an infeasible cut one watt lower, plus 894 zero-cap cases. Independent
exhaustive cut enumeration reproduces the aggregate caps across all
1,656 rate, start-state and site-day roles. Replay on a separate Python
version used the pinned original CSV and archival TSV with networking
disabled. The retained research files contain aggregate results only.
[Verification](workplace-ev-notice-verification.json)

The reported caps cover the admitted EV charging sessions on each
site's printed clock. They depend on ideal independent per-session
power limits and observed session windows and energy totals.
Contemporaneous remaining charge, actual charge profiles, shared
connector and feeder limits, and driver responses remain unmeasured.
