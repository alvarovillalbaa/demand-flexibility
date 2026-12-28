# Earlier recovery preserves more workplace EV charging service

At **11:00**, the inherited feeder limit suffices to complete all
**11** originally feasible days missed by event-aware charging if
the controller restores **598.531 seconds** of connected time at
each shortened deadline. The comparison holds the charge already
delivered fixed and restores time within each recorded departure.
Starting instead at the later of 11:00 and the first visible deficit,
the same feeder completes **9 of 11** days even after restoring the
whole 15 minutes. The other two need **500.22–588.36 W** more at
their recorded deadlines. [Asensio et al.](https://doi.org/10.7910/DVN/NFPQLW)

| Executed policy and recovery start | Missed days | Unchanged deadlines | Restore 5 min | Restore 10 min | Restore 15 min |
|---|---:|---:|---:|---:|---:|
| Event-aware, 11:00 | 11 | 4 | 8 | 11 | 11 |
| Event-aware, 11:00 or later visible deficit | 11 | 0 | 5 | 8 | 9 |
| Selected reserve, 11:00 | 6 | 3 | 5 | 6 | 6 |
| Selected reserve, 11:00 or later visible deficit | 6 | 0 | 2 | 3 | 4 |

The table holds the inherited post-event feeder limit fixed. It counts
days with enough capacity to finish every residual session, including
future arrivals. The two policies have different missed-day cohorts.

With a 25% increase to the inherited feeder cap, the largest minimum
restoration is **506.345 seconds** for event-aware and **423.605
seconds** for the selected reserve. Both values hold at either start
time. They also hold at unlimited feeder power, where the 6.6 kW
individual charger limit still applies. At the later cut, restoring
five minutes with 25% headroom still completes only nine of the eleven
event-aware days. Restoring ten minutes completes all eleven.

The analysis assumes the hypothetical recovery controller knows the
whole day's roster. Windows, charge requirements and fixed-prefix
deliveries follow the earlier modeled study. Scheduling remains ideally
interruptible. Actual departure flexibility and field recovery remain
unverified. The audit checks 136 minimum restorations and 136 feeder
power minima. Only aggregate results are retained.
[Method](../../../../successors/workplace-ev-deadline-rescue-v1/README.md) ·
[Exact aggregates](../../../../successors/workplace-ev-deadline-rescue-v1/results/study.json) ·
[Verification](workplace-ev-deadline-rescue-verification.json)
