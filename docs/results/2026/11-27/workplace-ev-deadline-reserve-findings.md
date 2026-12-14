# Post-event charging headroom under earlier deadlines

When every charging window closes **15 minutes earlier**, adding 25%
feeder headroom after 11:00 still permits zero charging during
09:00–11:00 on **81 of 414 site-days at 3.3 kW per session** and
**113 of 414 at 6.6 kW**. The previous counts with no deadline advance
were 144 and 157. Adding headroom only before the event leaves zero
event-free days at every tested positive advance. Arrivals and all
1,021 recorded energy obligations stay fixed. [Workplace source](https://doi.org/10.7910/DVN/NFPQLW) ·
[Frozen method](../../../../successors/workplace-ev-deadline-reserve-v1/README.md)

| Common deadline advance | Zero-event days, 3.3 kW, after-only | Zero-event days, 6.6 kW, after-only |
| ---: | ---: | ---: |
| 0 min | 144/414 | 157/414 |
| 15 min | 81/414 | 113/414 |
| 30 min | 35/414 | 49/414 |
| 60 min | 5/414 | 6/414 |

Among the original after-only zero-event days, the median tolerable
advance is **16 min 53 s** at 3.3 kW and **21 min** at 6.6 kW.
With original symmetric power or before-only headroom, the median is
one second among the respective original zero-event days. Adding the
margin both before and after gives the same zero-event counts as
after-only at all four tested advances. The search stops at one hour,
leaving the five and six cases still feasible there right-censored.
[Exact aggregate results](../../../../successors/workplace-ev-deadline-reserve-v1/results/study.json)

At the 15-minute advance and 3.3 kW, 143 days include a session that
cannot receive its energy at its individual rate. One additional day
fails under the shared feeder caps in the after-only arm, even when
the event cap is unrestricted. At 6.6 kW these counts are seven and
15. They are retained in the 414-day denominator alongside the days
that meet service with positive event charging.

The original CSV was recovered from a public mirror by restoring CRLF
line endings. Its byte length, SHA-256 and publisher MD5 match the
registered source. The two publisher representations were compared in
the preceding study. This run used the original CSV and independently
reconstructed its admitted roster and all four baseline distributions.
The audit checked 9,712 continuous event calculations and 734
whole-second reserve thresholds across the paired arms.
[Source manifest](../../../../successors/workplace-ev-notice-v1/source.json) ·
[Prior asymmetric study](../11-25/workplace-ev-asymmetric-cap-findings.md) ·
[Verification](workplace-ev-deadline-reserve-verification.json)

The results concern earlier closure of modeled charging windows with
full knowledge of each day's session roster. Actual driver departure
times, feeder headroom and live dispatch performance remain open.
