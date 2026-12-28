# Feeder reserve can recover only some missed workplace EV days

At **11:00**, seven of the event-aware scheduler's eleven
originally feasible missed days can still complete. Four need
only a different continuation at the existing feeder limit.
Three need **40.27–147.43 W** of additional feeder power.
On the other four days, an unfinished session needs more energy
than its remaining connected time allows at **6.6 kW**.
[Asensio et al. archive](https://doi.org/10.7910/DVN/NFPQLW) ·
[Prefix-loss study](workplace-ev-prefix-loss-findings.md)

| Policy and recovery cut | Matched missed days | Existing feeder | +25% feeder | +50% feeder | Unlimited feeder |
| --- | ---: | ---: | ---: | ---: | ---: |
| Event-aware, 11:00 | 11 | 4 | 7 | 7 | 7 |
| Event-aware, 11:00 or later visible deficit | 11 | 0 | 6 | 7 | 7 |
| Earlier-day reserve, 11:00 | 6 | 3 | 3 | 3 | 3 |
| Earlier-day reserve, 11:00 or later visible deficit | 6 | 0 | 2 | 3 | 3 |

The later cut is the greater of 11:00 and the first
arrived-request deficit crossing. With the event-aware scheduler,
waiting for this cut leaves the same seven recoverable days,
all requiring additional power. Their median required boost is
**227.85 W** and their maximum is **1,668.89 W**. Under the
earlier-day reserve, the three recoverable missed days have
a median boost of **1,191.89 W** at the later cut.
The policies' missed-day cohorts differ.

In all unlimited-feeder exclusions, the affected session is
still connected at the cut. The remaining charging time and
per-session power cap are binding. A larger shared feeder alone
leaves the obligation unsatisfied.

The counterfactual freezes all charging before each cut. It
allows the subsequent controller to see the whole day's requests,
uses unchanged shortened deadlines and assumes ideal interruptible
charging. The audit reconstructs the archive and checks the
minimum caps with exact feasible flows and deficient cuts.
Actual request visibility, charger limits, attendance and field
recovery remain unverified.
[Frozen method](../../../../successors/workplace-ev-rescue-cap-v1/README.md) ·
[Exact aggregates](../../../../successors/workplace-ev-rescue-cap-v1/results/study.json) ·
[Verification](workplace-ev-rescue-cap-verification.json)
