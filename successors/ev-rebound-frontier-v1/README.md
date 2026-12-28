# Exact EV peak trade-off

This EN-05 successor uses the same UTC calendar and inferred charging
sessions as [metered EV shifting](../metered-ev-shift-v1/README.md).
The source is the [Open Power System Data Household Data release](https://data.open-power-system-data.org/household_data/2020-04-15),
based on CoSSMic measurements and licensed CC BY 4.0.

Let (B) be the recorded daily gross peak, (E) the candidate event
peak and (R) the candidate post-event peak. The hourly cap is (B)
before the event, (E) from 16:00 through 19:00 UTC, and (R) from
20:00 UTC to midnight, under the parent convention that differences
are assigned to their later nominal-hour label. For any hour with
gross background (b), a session with rate (r) can use
(min(r,max(0,mathrm{cap}-b))) kWh in the one-hour bucket. Each
session's demand must fit inside the sum of its hourly headroom. This
condition is sufficient because charging is divisible and the session
windows are disjoint.

The reported region covers (E) up to its recorded value and (R)
up to (B). Each cell is cut at every cap where headroom changes slope
and at the recorded post-event peak. Its vertices describe the closed
feasible polygon, segment, or point in exact kW. An independent scalar
inversion checks the two selected points, including the slice that
limits (R) to its recorded value. Hourly witnesses preserve each
session's AC input. Their full-day peak can differ from the parent's
daily optimum because this study minimizes the event and post-event peaks.

Use Python 3.11 or newer from any directory. Supply the independently
recorded SHA-256 of `freeze.json` to replay the archived result.

```sh
python3 -B /path/to/ev-rebound-frontier-v1/run.py replay --freeze-sha256 <sha256>
```

[Findings](../../docs/results/2026/11-25/ev-rebound-frontier-findings.md)
· [Verification](../../docs/results/2026/11-25/ev-rebound-frontier-verification.json)
