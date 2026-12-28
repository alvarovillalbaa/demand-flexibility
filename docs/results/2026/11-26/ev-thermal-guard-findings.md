# Event peak reductions under a chronological thermal guard

Requiring both the daily thermal peak and the closing state to
stay at or below the recorded trajectory preserves **9.01%** of
the aggregate event peak reduction from the post-event-guarded
schedule. The mixture policy reduces the gross hourly peak in
**3 of 73** analyzed charging days. Its mean reduction is
**6.559 W** over those 73 days, compared with **72.808 W** for
the electrical reference. The event runs from 16:00 to 20:00 UTC.
[Prior thermal carry](ev-thermal-carry-findings.md)

| Policy | Days with positive reduction | Positive reference reductions fully retained | Mean reduction over 73 days | Share of summed reference reduction |
| --- | ---: | ---: | ---: | ---: |
| Post-event electrical guard | 13 | 13 | 72.808 W | 100% |
| Whole archived schedules with thermal guard | 1 | 1 | 0.014 W | 0.019% |
| Partial schedules with thermal guard | 3 | 1 | 6.559 W | 9.008% |

Both thermal arms keep every admitted daily peak and closing state
at or below the recorded trajectory through all 95 complete days.
The result holds at both power boundaries, all seven registered
retentions and every shared initial state within each run's declared
interval. The whole-schedule arm retains one modeled 1 W reduction.

## Where partial schedules helped

On March 9, 2016, applying 38.7% of the change from the recorded
profile to an archived schedule saves 247.680 W of event peak
against a 442 W reference reduction. On August 13 it saves
230.092 W against 943 W, using 24.4% of the candidate change.
One extra lattice step on either date would raise the signed net
grid closing state, at retention 1/2 and 1/4 respectively.
The mixture arm reallocates 2.590 kWh across the cohort while
preserving each session's AC energy.

## Evidence and scope

The offline replay follows 20 runs of continuous household
measurements and restarts at data gaps. It chooses each day's
best event reduction within a fixed library, using recorded
hourly inputs and a 0.001 mixture grid. Its closing comparison
preserves the next day's recorded thermal headroom under the
declared model. The results characterize the cost of this
particular guard and library. The globally best sequence, new
schedules, between-anchor retention and measured transformer
behavior remain open.
[CoSSMic household data](https://data.open-power-system-data.org/household_data/2020-04-15) ·
[Source binding](../../../../successors/metered-ev-shift-v1/source-binding.json)

The independent audit verifies 439 candidate schedules, 878
fraction limits and 2,660 day-policy-boundary-retention paths.
It checks the optimum against adjacent grid choices and carries
the closed state forward. The Python 3.11 replay matches the
Python 3.12 first result byte for byte with networking and
writes disabled.
[Protocol](../../../../successors/ev-thermal-guard-v1/protocol.json) ·
[Machine results](../../../../successors/ev-thermal-guard-v1/results/study.json) ·
[Verification](ev-thermal-guard-verification.json)
