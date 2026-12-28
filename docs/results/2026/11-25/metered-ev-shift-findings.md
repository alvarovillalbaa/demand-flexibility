# Two additional hours capture the modeled evening peak reduction

The exact evening peak falls on **13 of 73 analyzable charging
days** when the release-to-deadline window can extend by up to two
hours. A six-hour extension gives the same minimum evening peak
on every day. The largest evening reduction is **1.571 kW**.
The selected six-hour schedules raise the post-event peak on 18
days, versus three with two hours. Every selected evening
schedule stays within the recorded full-day peak.
[Original CoSSMic release](https://data.open-power-system-data.org/household_data/2020-04-15) ·
[Protocol](../../../../successors/metered-ev-shift-v1/protocol.json)

| Maximum extension (h) | Evening objective, days with lower evening peak | Evening objective, days with higher post-event peak | Full-day objective, days with lower full-day peak | Full-day objective, days with higher evening peak |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 9 | 1 | 43 | 9 |
| 2 | 13 | 3 | 54 | 17 |
| 6 | 13 | 18 | 54 | 16 |

The evening objective minimizes the 16:00–20:00 UTC
peak first and the full-day peak second. At that same best evening
peak, six hours reduce the secondary full-day peak further on 17
days. The median evening reduction across all 73 days is zero.
Across the 13 days with an improvement at two hours, the mean
reduction is 0.410 kW. The choice of objective changes which
peaks fall while conserving the same charging energy.

## Data and service boundary

The 2016 calendar includes 366 days of one pseudonymous residence.
The analysis separately retains 271 unavailable days, eight
with charging at a day boundary, and 14 complete days with zero recorded
charging. The 73 analyzed days include 24 with charging during
the evening event. The hour ledger records 2,798 interpolation
refusals and one negative derived background.

The study uses **210.456 kWh of recorded EV input** in 103
observed charging runs. Each assigned run conserves its AC input
energy and stays under its observed maximum hourly input. Gross
demand is grid import minus grid export plus PV output. The four
published cumulative registers are bound to the EN‑03 archive by
source-body hashes. Hourly increments and modeled session bounds
retain their respective measurement and assumption roles.
[Source binding](../../../../successors/metered-ev-shift-v1/source-binding.json)

The two additional hours and six additional hours are alternative
availability assumptions. Unknown connection times, battery-side
charge, vehicle-user constraints, causal baseline identification
and response to activation remain open.

## Verification

A separate reader reconstructs every source admission. It checks
the 438 schedules, 10,512 hourly assignments and 657 peak optimum
certificates with exact arithmetic. Python 3.11 and 3.12 reproduce
the study and audit byte for byte.

[Exact study](../../../../successors/metered-ev-shift-v1/results/study.json) ·
[Independent audit](../../../../successors/metered-ev-shift-v1/results/audit.json) ·
[Verification](metered-ev-shift-verification.json)
