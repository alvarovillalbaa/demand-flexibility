# Daily EV thermal carry under hourly retention changes

The fixed-retention repair loses its closing-state guarantee on
March 9 and 10 when retention can vary independently each hour
between 0.625 and 0.875. The largest increase is **0.158709 kW²**
on the signed net power boundary on March 9. It persists on March 10
with unchanged charging. Every complete day closes without an
increase when retention may vary within 0.75 ± 0.0763. At a
radius of 0.0764, March 9 admits a positive closing difference.
The largest symmetric radius lies in **[0.0763, 0.0764)**.

A repair constrained to the original partial schedule directions
protects both daily closing states on **all 95 complete days**
throughout the wider 0.625–0.875 band. It retains **4.348%**
of the reference electrical event reduction, about **3.166 W**
averaged over 73 charging days. The fixed-retention repair retained
2.837% and 2.065 W. These arms answer different thermal questions.
The new repair protects the closing state under hourly variation
inside the sensitivity band. The previous repair tested closing and
peak across the entire domain with retention fixed within a run.
[Fixed-retention findings](../11-26/ev-thermal-retention-findings.md)

| Inherited or repaired policy | Days with possible closing increases, 0.625–0.875 hourly | Days with possible closing increases, 0–1 hourly | Same-hour proof of peak nonincrease, 0.625–0.875 hourly | Mean event reduction across 73 charging days |
| --- | ---: | ---: | ---: | ---: |
| Whole schedules | 0 | 1 | 94 | 0.014 W |
| Partial schedules | 2 | 7 | 91 | 6.559 W |
| Fixed-retention repair | 2 | 3 | 92 | 2.065 W |
| Hourly-band repair | 0 | 5 | 93 | 3.166 W |

The hourly-band repair refuses the smallest nonzero blend on
March 9. A fraction of 0.001 increases the worst signed net
closing by about 0.000460 kW². It keeps the original fraction
of 0.244 on August 13 and the full direction on August 30.
Their event reductions are 230.092 W and 1 W, respectively.
Those two dates lack same-hour peak certificates. A positive
same-hour difference alone leaves the peak comparison unresolved.
The repair's fractions are sharp on their respective 0.001
lattices with each preceding repaired state fixed.

The source contains 366 calendar roles, 95 complete days and
20 runs separated by gaps. The observed and rescheduled paths
start each run from the same state. Their difference has no
dependence on the value of that common opening. Maximizing the
linear hourly retention update over its two endpoint coefficients
gives the attainable worst closing state by induction. The
audit independently rebuilds the CoSSMic meter tape, checks
the endpoint-weighted witness for each bound and verifies
service and charging power for every changed profile.
[Method](../../../../successors/ev-hourly-retention-v1/README.md) ·
[Exact results](../../../../successors/ev-hourly-retention-v1/results/study.json) ·
[Audit](../../../../successors/ev-hourly-retention-v1/results/audit.json)

The input loads come from measured CoSSMic channels. The state
is a modeled squared-power proxy with no temperature calibration.
The retention band is an assumption for sensitivity analysis.
[Open Power System Data, Household Data v2020-04-15](https://data.open-power-system-data.org/household_data/2020-04-15) ·
[Verification](ev-hourly-retention-verification.json)
