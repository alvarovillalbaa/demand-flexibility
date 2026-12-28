# Exact backup stock reads under delivered-power meter error

Across three synthetic heating plants and two meter error levels, restoring the exact-stock restriction guarantee took **0–1 backup reads at 25 W of feeder headroom** and **0–2 at 100 W**. At 250 W of headroom and ±100 W meter error, the cold, mild and warm cases required **13, 19 and 19** reads, respectively. These are minimum worst-case budgets over all allowed restriction and meter sequences. A given sequence can use fewer reads. [Exact results and policy traces](../../../../successors/thermal-recovery-meter-backup-v1/results/study.json)

## Guaranteed restriction hours and minimum backup reads

Headroom is relative to each plant's no-restriction recovery minimum. The target column gives the number of unannounced restricted hours covered with exact hourly stock. Each meter column gives the restriction hours covered by power readings alone, followed by the minimum exact backup reads needed to recover that row's target. The recovery horizon is 24 hours. [Delivered-power comparison](../12-03/thermal-recovery-meter-readout-findings.md)

| Headroom | Plant | Target hours | ±50 W meter only / backups | ±100 W meter only / backups |
|---|---|---:|---:|---:|
| 25 W | Cold | 7 | 6 / 1 | 6 / 1 |
| 25 W | Mild | 7 | 6 / 1 | 6 / 1 |
| 25 W | Warm | 6 | 6 / 0 | 6 / 0 |
| 100 W | Cold | 9 | 8 / 1 | 8 / 2 |
| 100 W | Mild | 9 | 9 / 0 | 8 / 1 |
| 100 W | Warm | 9 | 9 / 0 | 9 / 0 |
| 250 W | Cold | 13 | 13 / 0 | 11 / 13 |
| 250 W | Mild | 15 | 14 / 2 | 11 / 19 |
| 250 W | Warm | 17 | 15 / 4 | 11 / 19 |
| Full plant | Cold | 23 | 23 / 0 | 23 / 0 |
| Full plant | Mild | 23 | 23 / 0 | 23 / 0 |
| Full plant | Warm | 23 | 23 / 0 | 23 / 0 |

At 250 W of headroom and ±100 W meter error, plant-specific stock feedback gives targets of 13, 15 and 17 hours. The meter alone gives 11 hours in all three plants. The higher backup budgets therefore buy different numbers of additional restriction hours. At full modeled plant power, the delivered-power meter alone retains 23 hours in all three plants at both meter errors.

## When a fixed reading time suffices

All six cases requiring one adaptive read also support at least one predetermined backup slot. The table gives zero-based recovery hour indices, with each read available at that hour's end. At 25 W headroom, the cold and mild cases can both use hour 0 at either meter error. The cold case at 100 W headroom and ±50 W can use hour 1 or 11. The six cases with budgets above one rule out a single fixed slot. [Opening-stock bands by slot](../../../../successors/thermal-recovery-meter-backup-v1/results/study.json)

| Headroom | Plant | Meter error | Feasible fixed slot indices |
|---|---|---:|---|
| 25 W | Cold | ±50 W | 0 |
| 25 W | Cold | ±100 W | 0 |
| 25 W | Mild | ±50 W | 0, 1, 11 |
| 25 W | Mild | ±100 W | 0, 1, 11 |
| 100 W | Cold | ±50 W | 1, 11 |
| 100 W | Mild | ±100 W | 0, 1, 11 |

## Evidence and applicability

The controller propagates the exact stock whenever the power reading identifies the physical outcome. Where the error bands overlap, it can take a stock read immediately and use the exact reading to identify the outcome. Backward propagation over remaining restrictions and backup reads gives the viable opening-stock unions. Every budget below the reported minimum excludes the actual opening stock. The first attaining budget contains it. The audit independently eliminates the command variable. It checked 89 adaptive budget entries, all 144 fixed-slot entries in the six one-read cases and 48 full plant trajectories. The largest trajectory discrepancies were below (4.5\times10^{-16}) kW and (5.4\times10^{-15}) kWh thermal. [Method](../../../../successors/thermal-recovery-meter-backup-v1/README.md) · [Verification](thermal-recovery-meter-backup-verification.json)

This is a retrospective sensitivity analysis on the pinned EN-04/EN-05 cases. A technical preflight exercised the calculator and audit on those cases before the sealed capture. The bounds assume perfect backup readings available on demand, a known thermal model and exact reconstruction at every hour through terminal readback. Calibration and field behavior, uncertainty in backup readings, guaranteed schedules with several fixed slots and controllers that defer resolving ambiguous stock are outside the evaluated scope.
