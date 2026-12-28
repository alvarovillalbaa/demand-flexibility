# Thermal recovery during one missing stock reading

The [reserve energy study](../thermal-recovery-reserve-energy-v1/README.md)
assumes a fresh stock reading each hour. This successor allows any one of the
23 interior readings to be absent. Its position is known before the preceding
command. The two surrounding heat requests therefore share the same last
measured stock. An exact reading at the end of the gap restores feedback.

A restriction replaces the corresponding requested stock increment by its
minimum with the restricted increment ceiling. The two independent
reductions combine additively after discounting the first by retention.
Each of the four possible patterns over the gap must stay inside the tank
and reach a viable stock for its remaining restriction budget. If several
patterns explain the resumed reading, the controller retains the largest
remaining budget. The corresponding viability interval is contained in the
intervals for all smaller budgets.

The exact two-hour projection eliminates both commands using their interval
bounds and the range of their weighted sum. A backward reserve recursion
incorporates the resulting stock interval before the gap. A separate
elimination and audit certifies both feasible and infeasible cap endpoints.

```sh
python3.12 -B successors/thermal-recovery-missing-reading-v1/run_gap.py replay --freeze-sha256 FREEZE_PIN --study-sha256 STUDY_PIN
python3.12 -B successors/thermal-recovery-missing-reading-v1/run_gap.py audit --freeze-sha256 FREEZE_PIN --study-sha256 STUDY_PIN
```
