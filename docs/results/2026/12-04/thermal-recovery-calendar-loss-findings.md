# A common thermal stock-read calendar with one possible outage

Reserving **hours 0–21** retains the original no-outage guarantee in all 24 cases and matches the maximum one-outage guarantee obtained by reserving all 24 hours. Every one of those 22 reservations is necessary for these two objectives. The previous common calendar had 20 slots. Adding hour 1 restores the cold case's 9-hour guarantee at 100 W headroom and ±50 W meter error. Adding hour 8 restores the warm case's 17-hour guarantee at 250 W headroom and ±50 W. [Exact schedules and stock bands](../../../../successors/thermal-recovery-calendar-loss-v1/results/study.json) · [Previous calendar](thermal-recovery-fixed-calendar-findings.md)

## Guarantee when the outage is known before the affected command

The table gives the minimum number of guaranteed restricted hours across the three modeled plants. A backup can fail in any single reserved hour. Headroom is measured from each plant's no-restriction recovery minimum. The new 22-slot calendar retains each plant's full target in 18 of 24 cases. The previous 20-slot calendar retains 16, and the selected case-specific minimum calendars retain 12.

| Headroom | ±50 W, 20 slots | ±50 W, 22 slots | ±100 W, 20 slots | ±100 W, 22 slots |
|---|---:|---:|---:|---:|
| 25 W | 6 | 6 | 6 | 6 |
| 100 W | 8 | 9 | 8 | 8 |
| 250 W | 13 | 13 | 12 | 12 |
| Full plant | 23 | 23 | 23 | 23 |

Even with all 24 hours reserved, a single outage costs one restricted hour in six cases. These are the cold plant at 25 W headroom under both meter errors, the cold plant at 100 W headroom and ±100 W, and the three plants at 250 W headroom and ±100 W. In the last group, guarantees drop from 13, 15 and 17 hours to 12, 14 and 16 for the cold, mild and warm plants. [Case-level guarantees](../../../../successors/thermal-recovery-calendar-loss-v1/results/study.json)

## When the outage is discovered

Notice immediately before the affected command gives the same opening-stock sets as knowing the entire outage schedule before recovery in every tested case and calendar. The independent audit compared 1,730 opening-stock entries and checked 1,684 slot omissions across distinct case and calendar combinations. With notice after commanding, the meter-only bounds apply. Before any failure has occurred, an ambiguous power report could coincide with the single allowed failure. Exact reconstruction therefore requires every command on the no-failure history to be safe with the meter alone. At 250 W headroom and ±100 W error the three guarantees then fall to 11 hours each. [Derivation](../../../../successors/thermal-recovery-calendar-loss-v1/README.md)

The lower bound of 22 slots consists of the 16 previously required for the no-outage targets and six additional slots required by the one-outage targets. For each new mandatory slot, the study records a case that misses its target when that slot alone is withdrawn from the full schedule. The analysis assumes exact opening stock and available backup readings, a working delivered-power meter, and at most one backup outage. It is retrospective and synthetic. Field validation, correlated outages and recovery policies that carry unresolved stock remain outside scope. [Independent verification](thermal-recovery-calendar-loss-verification.json)
