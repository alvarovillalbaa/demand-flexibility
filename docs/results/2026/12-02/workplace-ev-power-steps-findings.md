# Discrete charging powers change workplace EV recovery

At the inferred warning, give the EV feeder 25% more power and
restore ten minutes of availability. With a 6.6 kW rated port,
the continuous control and steps through 500 W recover all
11 event-aware and all 6 selected-reserve misses. A 1 kW step
recovers 10 and 6. Full-power on/off control recovers 8 and 3.

| Port power step | Event-aware recovered | Selected-reserve recovered |
|---|---:|---:|
| Continuous | 11 of 11 | 6 of 6 |
| 100 W | 11 of 11 | 6 of 6 |
| 200 W | 11 of 11 | 6 of 6 |
| 500 W | 11 of 11 | 6 of 6 |
| 1,000 W | 10 of 11 | 6 of 6 |
| 6,600 W | 8 of 11 | 3 of 6 |

With on/off control at the warning, even the largest finite
headroom and restoration in the study, 50% and 15 minutes,
recover 9 of 11 and 4 of 6. With unlimited feeder power, on/off
control matches the continuous result at every tested cut and
restoration. It can reproduce intermediate charging powers
through duty cycling when the feeder permits it.

Binary control loses 146 of the 631 resource cases recovered by
the continuous control across both policy cohorts. All 146
losses come from serving fewer simultaneous full-power ports
under the finite feeder limit. The 100 W step loses four
resource cases, all in the event-aware cohort. One consequence
is that at the event end under the original feeder limit, the
first tested restoration that recovers all 11 event-aware
misses shifts from 10 to 15 minutes. A 1 kW step also reduces
the effective port ceiling to 6 kW. The 631 comparisons reuse
the same site-days across resource settings, and the two
policy cohorts can overlap.

The replay preserves the same 398 scored site-days and all 816
policy-day resource cases. It matches all 96 continuous count
controls. An independent audit reconstructs the prefixes
from the archive and checks the discretized limits using 3,585
exact flows and 380 explicitly enumerated subset support checks.
Python 3.11 reproduces the captured aggregate bytes, and Python
3.12 runs the audit in a Gitless stage. The input copy matched
the publisher SHA-256. [Harvard Dataverse archive](https://doi.org/10.7910/DVN/NFPQLW) ·
[Verification](workplace-ev-power-steps-verification.json)

Recovery is attainable in hindsight under the same assumed
connection windows and unlimited switching within an interval.
Minimum dwell, ramping, taper and driver response remain
unverified. [Method](../../../../successors/workplace-ev-power-steps-v1/README.md) ·
[Aggregate results](../../../../successors/workplace-ev-power-steps-v1/results/study.json)
