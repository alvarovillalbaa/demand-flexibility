# A clock rule captures most of the modeled evening peak opportunity

The clock rule lowers the evening peak on **13 of 73** CoSSMic
charging days. Those are all 13 days with a lower feasible peak under
perfect foresight. The rule reaches the exact minimum on eight of them
and captures **91.2%** of the hindsight reduction when summed across
all 73 daily evening maxima. It raises the evening peak on three other
days. The largest increase is 0.083 kW, and the other two are about
0.00033 kW each under the exact hourly model.
[Metered CoSSMic release](https://data.open-power-system-data.org/household_data/2020-04-15) ·
[Earlier perfect-foresight study](../../../../successors/metered-ev-shift-v1/README.md)

| Schedule | Lower evening peak | Reaches hindsight minimum among the 13 opportunities | Higher evening peak | Higher full-day peak | Higher post-event peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| Uniform charging | 7 | 0 | 33 | 7 | 2 |
| Clock with priority outside the event | 13 | 8 | 3 | 9 | 3 |
| Receding with last completed hour | 12 | 6 | 3 | 10 | 2 |
| Receding with last complete day | 8 | 6 | 6 | 10 | 1 |

The clock rule has the largest net evening reduction among the four
tested schedules. It recovers 4.860 kW out of the sum of 5.331 kW in
hindsight reductions across days. The last-hour and last-day rules
recover 4.617 and 2.788 kW respectively. These sums describe changes
in daily peak power. Charging energy stays at 210.456 kWh in each
schedule family. The clock rule lowers the evening peak without raising
the post-event peak on ten days.
[Exact daily schedules, peaks and signed rebound](../../../../successors/causal-ev-shift-v1/results/study.json)

## Information and service assumptions

All arms use the original two-hour extension, capped at the following
modeled release or the end of the UTC day. At modeled release each
arm receives its session energy, rate cap and deadline. The clock rule
allocates charge evenly across available hours outside the event up to
their total capacity and distributes any residual across event hours.
The two receding arms plan using background readings from completed
hours. They commit one hour and update after the meter bucket closes.
Of the 73 scored days, 58 have a complete profile from the immediately
preceding day, 14 use an older profile, and one uses the last-hour
fallback because there is no earlier complete profile.

The archive remains in EN-03 and supplies four content-pinned cumulative
registers. The analysis retains 271 unavailable days, eight days with
charging at a day boundary and 14 complete days without charging.
The meter data describe one residence. The session cards, availability
extension and hourly power modulation are assumptions. Driver behavior,
actual connection windows, control latency and field response remain open.
[Registered information set](../../../../successors/causal-ev-shift-v1/protocol.json) ·
[Producer binding](../../../../successors/metered-ev-shift-v1/source-binding.json)

The independent reader checks all 7,008 schedule intervals and 1,192
predicted-peak optimality certificates. Each modeled session delivers
its full energy before its deadline. Python 3.11 and 3.12 reproduce
the study and audit byte for byte.
[Exact audit](../../../../successors/causal-ev-shift-v1/results/audit.json) ·
[Verification](causal-ev-shift-verification.json)
