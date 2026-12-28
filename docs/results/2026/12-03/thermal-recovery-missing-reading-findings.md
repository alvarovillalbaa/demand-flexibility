# Thermal recovery when one stock reading is missing

Of the **72** previously feasible feeder-restriction cases,
**17** keep their exact minimum cap when any one of the
23 interior stock readings can be missing. Another **52**
need more power, and **3** become infeasible even with the
plant at its maximum. The earlier three exclusions with
fresh stock are also retained.
[Fresh-stock baseline](thermal-recovery-reserve-energy-findings.md)

| Heating case | Same minimum | Higher minimum | Newly infeasible at full power | Largest finite increase |
|---|---:|---:|---:|---:|
| Cold | 6 | 17 | 1 | 201.60 W |
| Mild | 6 | 17 | 1 | 492.79 W |
| Warm | 5 | 18 | 1 | 295.06 W |

With **25, 100 and 250 W** above each no-restriction minimum,
the number of restricted hours guaranteed across all three
cases falls from **6, 9 and 13** with fresh readings to
**5, 8 and 12**, respectively. With 23 of the 24 recovery
hours potentially restricted, every missing-reading position
is infeasible in each case even at the plant maximum.
[Earlier headroom bounds](../12-02/thermal-recovery-headroom-findings.md) ·
[Exact outcomes and cap brackets](../../../../successors/thermal-recovery-missing-reading-v1/results/study.json)

The missing hour is known from the start of recovery, so the
policy can prepare for it. It chooses the two surrounding
commands from the same exact stock reading and conservatively
updates the remaining restriction budget when feedback resumes.
At the inherited caps, 925 of the 1,656 combinations of
case, budget and missing hour are feasible. All 55 affected
cases fail at the old cap if the last interior reading is
absent. At the lower endpoint of the increased cap bracket,
the last gap is already feasible for seven cases with an
earlier gap still infeasible. Those budgets are 19, 21 and 22
hours in the cold case and 14, 16, 19 and 22 in the warm case.
Higher minima are enclosed to at most 1 mW. Raising the
nominal cap retains previously legal commands and their
restricted execution, so an infeasible lower endpoint
excludes all smaller caps.

The independent audit eliminates both control variables,
checks the cap endpoints and reproduces 87 full recovery
and late-continuation paths in the inherited plant.
The result uses exact readings outside the single announced
gap and the same synthetic forcing and terminal stock tolerance.
Unannounced outages and measurement noise remain open.
[Frozen method](../../../../successors/thermal-recovery-missing-reading-v1/README.md) ·
[Verification](thermal-recovery-missing-reading-verification.json)
