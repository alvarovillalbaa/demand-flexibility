# A shared outside-event cap limits workplace EV flexibility

With the shared cap before and after 09:00–11:00 set at the lowest
uniform charging cap that could serve the whole modeled day, **32 of
414 site-days** could eliminate event charging at 3.3 kW per session.
At 6.6 kW, **34 of 414** could. With unrestricted aggregate power
outside the event, those counts were 163 and 284. Allowing 25% more
outside-event power raised the coupled counts to 144 and 157.
[Frozen protocol](../../../../successors/workplace-ev-feeder-v1/protocol.json) ·
[Workplace session release](https://doi.org/10.7910/DVN/NFPQLW)

| Outside-event power assumption | Zero event peak at 3.3 kW | Zero event peak at 6.6 kW | Median event peak at 3.3 kW (kW) | Median event peak at 6.6 kW (kW) |
| --- | ---: | ---: | ---: | ---: |
| Independent per-session charging limits | 163/414 | 284/414 | 1.170 | 0.000 |
| Uniform reference cap | 32/414 | 34/414 | 2.797 | 2.795 |
| 125% of uniform reference cap | 144/414 | 157/414 | 1.440 | 0.834 |

At the uniform reference cap, the shared limit increased each day's
minimum event peak in 362 cases at 3.3 kW and 372 at 6.6 kW. The
median paired increases were 1.122 and 2.177 kW, respectively. Among
the days admitting zero event charging with independent session limits,
the median additional shared headroom needed for zero charge was
0.140 kW at 3.3 kW (163 days) and 0.490 kW at 6.6 kW (284 days).
[Aggregate cap distributions](../../../../successors/workplace-ev-feeder-v1/results/study.json)

The calculation preserves the 414 site-days and includes 521
eligible sessions on those days whose windows are entirely outside the
event, in addition to the original 500 overlapping sessions. Every
feasible schedule serves the same recorded energy within the admitted
windows. The common-rate source exclusions remain visible. All
4,140 requested optimization roles, including unattainable zero events,
match an independent calculation based on exact session-subset bounds.
[Verification](workplace-ev-feeder-verification.json)

The uniform reference is an optimized EV-only charging cap derived
separately for each site-day and per-session rate. These are perfect
hindsight schedules under ideal modulating charging. Actual site
load, installed feeder limits, shared connectors, measured charging
curves and driver response are outside the comparison.
