# Post-event headroom accounts for the new zero-charge days

Giving the EV feeder 25% more headroom after 11:00 increased the
number of site-days with no charging during 09:00–11:00 from
**32 to 144** at 3.3 kW per session and from **34 to 157** at
6.6 kW. Giving that margin only before 09:00 added no zero-charge
days. All comparisons use the same 414 site-days and require
the same 1,021 recorded charging obligations to be met.
[Frozen protocol](../../../../successors/workplace-ev-asymmetric-cap-v1/protocol.json) · [Workplace session release](https://doi.org/10.7910/DVN/NFPQLW)

| Shared outside-event cap | Zero-event days at 3.3 kW | Zero-event days at 6.6 kW | Median event peak at 3.3 kW (kW) | Median event peak at 6.6 kW (kW) |
| --- | ---: | ---: | ---: | ---: |
| Uniform reference before and after | 32/414 | 34/414 | 2.797 | 2.794 |
| 25% extra before only | 32/414 | 34/414 | 2.796 | 2.791 |
| 25% extra after only | 144/414 | 157/414 | 1.440 | 0.833 |
| 25% extra on both sides | 144/414 | 157/414 | 1.440 | 0.833 |

The reference is each day's lowest feasible uniform whole-watt EV
charging cap. The added caps are rounded up to a watt, and the event
minima are solved in continuous watts. The after-only option produces
a lower event peak than the before-only option on 354 days at
3.3 kW and 361 days at 6.6 kW. The before-only option produces a
lower peak on 11 days at each rate. At 6.6 kW, adding both margins
also lowers the 90th-percentile event peak by about 23 W relative to
after-only, while giving the same zero count and median.
[Exact aggregate results](../../../../successors/workplace-ev-asymmetric-cap-v1/results/study.json)

## Restrictions on where extra power can go

With unrestricted aggregate outside power, zero event charging is
possible on 163 days at 3.3 kW and 284 at 6.6 kW. In every one
of those cases, keeping the pre-event cap at the reference and
raising only the post-event cap far enough still permits zero event
charging. Raising only the pre-event cap leaves the zero count
at the reference in both rate cases.

Across the 447 zero-feasible site-day and rate combinations, the
analysis checks 901 exact vertices of the continuous feasible
boundary. An independent inversion of capped slice energy reproduces
all 3,312 event-cap optima. Flow witnesses independently verify
each minimum and vertex. [Symmetric predecessor](workplace-ev-feeder-findings.md) · [Verification](workplace-ev-asymmetric-cap-verification.json)

These are hindsight schedules on the admitted session windows and
energy. Actual pre-event and post-event site headroom, non-EV load,
charger constraints and dispatcher notice require separate evidence.
