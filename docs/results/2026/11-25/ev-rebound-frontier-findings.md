# How much of the EV peak reduction needs a later rebound?

With six additional charging hours, all 18 higher post-event peaks in
the previous schedules can be avoided while attaining the same minimum
evening peak on every day and keeping the full-day peak at or below its
recorded value. With two additional hours, two of the three previously
higher post-event peaks are avoidable at the same evening minimum. The
third day still has a lower evening peak under both peak caps.

| Added availability | Lower evening peak with both caps | Previous schedules with a higher later peak | Higher later peak required at exact evening minimum | Sum of daily evening reductions with both caps |
| ---: | ---: | ---: | ---: | ---: |
| 0 h | 9 of 73 | 1 | 0 | 4.835 kW |
| 2 h | 13 of 73 | 3 | 1 | 5.315 kW |
| 6 h | 13 of 73 | 18 | 0 | 5.331 kW |

The sum in the last column adds paired peak differences across dates.
It is a within-cohort comparison. On 2016-01-15 with two added hours
and the daily cap alone, the evening minimum of 2.100 kW requires a
post-event peak of at least 1.168 kW. Holding this peak at its recorded
1.104 kW gives an evening minimum of 2.116 kW, 16 W above the previous
minimum and 1.555 kW below the recorded evening peak. Both witnesses
have a full-day peak of 2.800 kW on that date, compared with 3.671 kW
recorded. Six added hours recover that 16 W while still respecting
1.104 kW after the event.

The post-event cap concerns power. In each of the two- and six-hour
cases, three guarded witnesses move more energy after the event than
recorded. Across the full cohort, net post-event energy changes by
+1.984 kWh and +2.048 kWh, respectively. The same 210.456 kWh of daily
AC charging is conserved across the 103 inferred sessions in each
availability case. For two and six hours, four guarded daily witnesses
also lower the full-day peak. These daily witness peaks follow from
optimizing the evening and post-event peaks under the recorded daily
cap.

The calendar is the same 366 UTC dates from the 2016
`DE_KN_residential4` feeder. It retains 271 unavailable days,
eight with a charging run potentially crossing the day boundary,
14 with no charging and 73 analyzed days. The result contains
219 exact feasible regions with 375 cells and 438 hourly witness
schedules. Direct headroom checks cover every retained vertex, and
scalar inversion agrees with both selected minima on each date and
availability case.
[Study and method](../../../../successors/ev-rebound-frontier-v1/README.md) ·
[Exact results](../../../../successors/ev-rebound-frontier-v1/results/study.json)

The feasibility region uses complete-day hindsight, fixed metered
background, divisible charging and modeled extensions beyond observed
activity. The source measures nominal-hour cumulative AC registers
from one household. Vehicle connection and charger limits for the
extended windows remain unverified, as do performance on other sites
and subhour peaks. A future prospective comparison would need
connection and deadline information available at dispatch time.
[Open Power System Data Household Data release](https://data.open-power-system-data.org/household_data/2020-04-15) ·
[Parent scheduling study](metered-ev-shift-findings.md)
