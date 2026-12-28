# Charger power, feeder headroom and connected time in workplace recovery

At the inherited feeder limit, **raising individual charger power
recovers no additional site-days** in either missed cohort at any
of the three intervention cuts or four restored windows. Every day
with a finite solution already fits the original 6.6 kW individual
rating. Across both cohorts, the largest finite minimum with
unchanged feeder power is about 6.220 kW.
[Workplace charging archive](https://doi.org/10.7910/DVN/NFPQLW)

At the inferred warning, **25% more feeder headroom and five
minutes of restored connection** work for all 11 event-aware
misses at a common charger rating of **8.654 kW**. The six
selected-reserve misses require **7.825 kW** under the same
resource choices. At 6.6 kW this combination completes 9 of 11
and 5 of 6, respectively. Restoring ten minutes with the same
feeder headroom reduces the required charger rating below 6.6 kW
in both cohorts.

| Intervention | Restored time | Feeder headroom | Event-aware cohort, 11 days | Selected-reserve cohort, 6 days |
|---|---:|---:|---:|---:|
| 11:00 | 10 min | Original | 6.220 kW | 5.395 kW |
| Inferred warning | 5 min | +25% | 8.654 kW | 7.825 kW |
| Inferred warning | 10 min | +25% | 6.220 kW | 5.395 kW |
| Inferred warning | 15 min | Original | 2 days blocked by feeder | 2 days blocked by feeder |
| 11:15 | 15 min | +25% | 1 day blocked by feeder | 7.639 kW |
| 11:15 | 15 min | +50% | 9.131 kW | 7.639 kW |

Ratings are upper-rounded displays of the exact smallest common
individual limit needed across a cohort. At 11:15 with at most
five minutes restored, two days in each cohort contain an unfinished
session with no remaining connected time. Neither aggregate nor
individual power can supply that residual in the model. The same
site-day may appear in both cohorts.
[Exact aggregate rates and blockers](../../../../successors/workplace-ev-charger-rescue-v1/results/study.json)

An independent audit replayed the two executed policies over all
398 scored site-days and checked all 816 recovery cases from
3,395 archival sessions. It verified 698 attainable minima,
86 aggregate feeder exclusions and 32 closed-window exclusions.
All 96 baseline count comparisons at 6.6 kW matched the restored
clock study. The export replayed the capture byte for byte and
the analysis retained only aggregates.
[Verification](workplace-ev-charger-rescue-verification.json) ·
[Method](../../../../successors/workplace-ev-charger-rescue-v1/README.md)

The recovery controller has full roster information, ideal
interruptibility and a fixed executed prefix. The archive supplies
recorded connections and energy. Actual continued connection after
notice, vehicle acceptance of higher power and field performance
remain open.

To reproduce the study, point `workplace_csv` at a temporary copy
that matches the [published CSV digest](../../../../successors/workplace-ev-notice-v1/source.json).
From the owner repository run

```sh
python3.12 -B tools/verify_charger_rescue_export.py \
  --csv "$workplace_csv" --replay-python python3.11 \
  --freeze-sha256 c33e7a33eb922588d4496deba6fcc9507231b22a04e101a27da7c12c1814402e \
  --study-sha256 385f2dd90c9d07cee35431230ad265b32fc019be70fa762fc8323a0eaaa57f4d
```
