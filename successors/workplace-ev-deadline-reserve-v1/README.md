# Workplace charging with earlier window closure

Keep all 414 site-days and 1,021 eligible sessions from the prior
asymmetric feeder study. Advance every closing time by 0, 15, 30 or
60 minutes. Keep arrivals, required energy and the 09:00–11:00 event
fixed. The original per-day reference stays fixed at each session
rate, as do its two 25% extra-capacity alternatives before and after
the event. [Source archive](https://doi.org/10.7910/DVN/NFPQLW) ·
[Prior study](../workplace-ev-asymmetric-cap-v1/README.md)

First check whether any session can no longer meet its energy at its
individual rate. Then solve the minimum event cap with the original
before and after caps. A remaining infeasibility indicates insufficient
shared capacity under those caps even with all individually available
event power. A feasible case either completes all sessions with zero
event charging or records the strictly positive minimum. Event-power
quantiles apply to the feasible cases and carry their own denominator.

For each originally zero-event case, find its largest tolerable common
deadline advance in whole seconds up to one hour. A case reaching one
hour may also tolerate a longer advance. A single feasible schedule
at the worst advance also fits less severe advances for the same
arrivals and obligations. The calculation uses the full site-day roster.

Source intake uses the exact original CSV and reproduces the earlier
four baseline distributions. The auditor separately parses the source
and inverts each subset's capped slice energy. Retained outputs contain
aggregate counts. Recorded session end timestamps supply the modeled
deadlines. Driver departures, feeder headroom and prospective dispatch
performance require separate evidence.

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run_reserve.py seal
python3.12 -B run_reserve.py capture --csv CSV --freeze-sha256 FREEZE
python3.11 -B run_reserve.py replay --csv CSV --freeze-sha256 FREEZE --study-sha256 STUDY
python3.12 -B audit_reserve.py --csv CSV --freeze-sha256 FREEZE --study-sha256 STUDY
```
