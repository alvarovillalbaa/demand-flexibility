# Fixed stock-read calendars for thermal recovery

In all 24 modeled cases, a predetermined calendar retains the exact-stock restriction-hour guarantee with the same number of reserved slots as the minimum worst-case number of on-demand reads. Each feeder cap and meter error also admits one shared calendar across the three plants at the largest of their individual counts. A single calendar covering **all 24 cases requires 20 of the 24 recovery hours**. A 19-slot calendar suffices at 250 W headroom and ±100 W meter error. The common calendar must also reserve hour 0 for the cold plant at 25 W headroom. [Exact schedules and opening bands](../../../../successors/thermal-recovery-fixed-calendar-v1/results/study.json) · [Adaptive backup comparison](thermal-recovery-meter-backup-findings.md)

## Shared calendar across plants at each feeder cap and meter error

The table gives one minimum calendar in each group. Hour indices are zero-based and a backup is available at the end of the indexed hour. Feeder headroom is measured from each case's no-restriction recovery minimum. The comparison preserves each plant's own target, including the 13, 15 and 17 restricted hours at 250 W headroom.

| Headroom | ±50 W slots | One ±50 W calendar | ±100 W slots | One ±100 W calendar |
|---|---:|---|---:|---|
| 25 W | 1 | 0 | 1 | 0 |
| 100 W | 1 | 1 | 2 | 0, 1 |
| 250 W | 4 | 4–7 | 19 | 2–7, 9–21 |
| Full plant | 0 | None | 0 | None |

## Why 19 slots fall short across all caps

The all-case optimum is **hour 0, hours 2–7 and hours 9–21**. Every feasible shared calendar must contain the 16 hours **0, 2, 3 and 9–21**. For each of these hours, at least one case fails with every other hour reserved. The audit independently checked all 56 ways to add three of the remaining eight slots. Every candidate failed for the mild plant at 250 W headroom and ±100 W meter error. Because each additional slot can only help, this also excludes every smaller calendar. [Independent verification](thermal-recovery-fixed-calendar-verification.json)

The shared calendar determines backup availability. The hourly command policy still uses the known plant, cap and meter error. The on-demand count is a worst-case budget, and actual reads under a particular disturbance can be fewer than the number of fixed slots that must be kept available. This retrospective calculation reused the previously sealed synthetic cases. Field metering, imperfect or missed scheduled reads, and controllers that defer resolving ambiguous stock are outside the evaluated scope.
