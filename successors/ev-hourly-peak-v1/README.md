# Daily peak bounds with hourly-varying retention

The [hourly closing study](../ev-hourly-retention-v1/README.md)
certified 93 daily peaks by comparing the two states at the
same hour. Use the same schedule, common opening ranges and
independent hourly 0.625–0.875 coefficients. On the two pending
dates compare each alternative state with any recorded hour
of that day, including the opening.
[CoSSMic data](https://data.open-power-system-data.org/household_data/2020-04-15)

For alternative hour i and recorded hour j, compute the exact
maximum of Aᵢ − Bⱼ over admissible histories. When i is later,
the open-to-close maximum over its suffix is a convex envelope
of increasing affine maps, pAⱼ + c. This follows by taking the
larger of the two endpoint transitions at each step. The
supremum of pAⱼ − Bⱼ + c is then an exact scalar maximum over
the common prefix. Both original trajectories have the same
coefficients, so their linear combination follows the same
recurrence with the corresponding linear combination of heat.
When j is later, apply the upper-envelope construction to −B.
This gives the prefix combination Aᵢ − pBᵢ + c. In both cases
the common opening can be set to its maximizing endpoint.

For each alternative hour take the smallest paired maximum
over recorded comparators. The largest of those bounds gives
an upper bound on the worst daily peak difference. The
recorded comparator can depend on the alternative hour and
opening interval. A shared history gives an attainable lower
bound by replaying both entire peaks. If needed, bisect the
common opening interval and keep a cover of closed cells.
Positive witnesses and nonpositive upper bounds give sign
decisions. Equality of the bounds proves the worst difference.

The audit independently propagates the two-state convex hull
for each selected comparator. Holding one coordinate fixed at
its requested hour preserves the pair of interest. At every
transition, the image for an interior coefficient is a convex
combination of the endpoint images of the same state. Taking
the convex hull therefore gives exact support in any direction.
The audit uses the functional (alternative minus recorded).

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run_peak.py replay --freeze-sha256 <pin>
python3.12 -B audit_peak.py --freeze-sha256 <pin> --study-sha256 <pin>
```

Both peak comparisons concern the same squared-power proxy.
Actual transformer temperature and operating limits remain open.
