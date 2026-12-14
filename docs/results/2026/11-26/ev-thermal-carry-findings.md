# Thermal carry after shifting EV charging

At **75% hourly retention**, the schedule selected by the isolated
day certificates raises the chronological gross-load thermal proxy
on **19 of 95 complete days**, for every shared initial state in
the corresponding run. Eighteen of those days have exactly the
recorded charging schedule. Twelve of the 19 are among the 73
analyzed charging days. The largest increase is **0.369 kW²** on
January 21, 2016. Charging on that date is unchanged. The preceding
day's gross peak falls by 1.573 kW² under the same replay.
[Isolated-day study](ev-squared-load-findings.md)

## Chronological peak increases

A day enters the increase count when some admitted common run
opening produces a positive peak difference. The next column counts
the subset that increases for every such opening. The magnitudes
are maxima over days and openings, rounded from the exported bounds.

| Hourly retention | Power boundary | Schedule | Any opening | Every opening | Unchanged charging on increased days | Largest increase (kW²) |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 75% | Gross | Post-event guarded | 14 | 13 | 9 | 0.579 |
| 75% | Gross | Periodic certificates | 19 | 19 | 18 | 0.369 |
| 75% | Signed net grid | Post-event guarded | 7 | 7 | 5 | 0.053 |
| 75% | Signed net grid | Periodic certificates | 15 | 15 | 13 | 0.005 |
| 90% | Gross | Post-event guarded | 9 | 7 | 4 | 0.278 |
| 90% | Gross | Periodic certificates | 8 | 8 | 7 | 0.046 |
| 90% | Signed net grid | Post-event guarded | 1 | 1 | 0 | 0.063 |
| 90% | Signed net grid | Periodic certificates | 11 | 10 | 7 | 0.078 |

At 90% retention, the signed net grid result for August 11
depends on the opening state. It falls by 0.199 kW² from a cold
start. Its maximum increase is 0.078 kW² at an interior common
opening of about 13.44 kW². This is the first day of a six-day
run. Checking only the cold start misses that increase.

## Inputs and verification

All 366 original calendar roles are retained. The four meter
feeds support 95 complete days in 20 separate runs, with a longest
run of 44 days. Eight complete days with boundary-censored sessions
and 14 days without charging contribute unchanged hourly power and
carry state. The 271 unavailable days separate runs. The periodic
policy applies the existing certified selection on 72 analyzed
days and uses observed charging on the remaining day.
[CoSSMic household data](https://data.open-power-system-data.org/household_data/2020-04-15) ·
[EN-03 source binding](../../../../successors/metered-ev-shift-v1/source-binding.json)

The independent audit checks 145 service-constrained schedule
uses, 2,660 day-policy-boundary-retention comparisons, and 1,411
interior breakpoints. Python 3.11 reproduces the Python 3.12 first
result byte for byte with no network or source-tree writes.
[Protocol](../../../../successors/ev-thermal-carry-v1/protocol.json) ·
[Machine results](../../../../successors/ev-thermal-carry-v1/results/study.json) ·
[Verification](ev-thermal-carry-verification.json)

The exact signs and bounds apply to the squared hourly kW proxy
at seven fixed retention values. The end-of-hour state and the
following opening are the same endpoint. The replay gives no
evidence between retention anchors, through meter gaps, or for
actual transformer temperatures and feeder operation.
