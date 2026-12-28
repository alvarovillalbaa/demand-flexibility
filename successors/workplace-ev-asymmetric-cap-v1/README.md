# Shared workplace charging capacity before and after an event

Use the 414 admitted site-days from the [symmetric feeder study](../workplace-ev-feeder-v1/README.md).
The event remains 09:00–11:00. Give the periods before and after it
separate EV-only power caps. Reuse each admitted charging window and
energy obligation at both 3.3 and 6.6 kW per session.
[Harvard Dataverse workplace release](https://doi.org/10.7910/DVN/NFPQLW)

For a subset of sessions, its available energy in a time slice is
the slice duration times the smaller of its combined session power
and the shared cap. A cut can put the slice on either side of the
flow network. Minimizing that choice independently for each slice
gives the smaller of those two bounds. Feasibility is equivalent to
the subset's obligation being at most its summed available energy
for every subset of sessions.

In each of the three periods, the available energy is a concave
piecewise-affine function of its cap, equal to the minimum of the
extensions of its affine pieces. Therefore every combination of one
piece per period gives a linear constraint on the three capacities.
Fix the pre-event and post-event caps to derive the exact minimum
event cap. Set the event cap to zero to derive the lower boundary of
the feasible region, where the minimum post-event cap is the maximum of affine
lower bounds in the pre-event cap. Zero post-event slopes instead
bound the pre-event domain or certify infeasibility.

The calculation keeps all breakpoints in memory and independently
checks flow at them. The output contains aggregate cohort counts,
cap distributions and verification totals. Supply the original
CSV and tabular export as local inputs. Exact pins are in the
[source card](../workplace-ev-notice-v1/source.json).

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run.py replay --csv CSV --tsv TSV --freeze-sha256 <recorded-freeze-sha256>
```

[Protocol](protocol.json) · [Findings](../../docs/results/2026/11-25/workplace-ev-asymmetric-cap-findings.md) · [Verification](../../docs/results/2026/11-25/workplace-ev-asymmetric-cap-verification.json)
