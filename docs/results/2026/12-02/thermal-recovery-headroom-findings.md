# Thermal recovery when feeder headroom can be withdrawn

How much firm recovery power do the three archived heating cases need if the
feeder sometimes permits only the power drawn by the corresponding baseline
hour? The event and useful heat stay fixed. Recovery occupies the 24 hours
starting at hour 20. The controller knows the heat-demand and COP paths, learns
the current restriction before issuing a command, and knows only the maximum
number of restrictions still possible. Any placement within that budget is
allowed. In a restricted hour the power cap is the smaller of the ordinary
recovery cap and that hour's baseline draw.

## Result

The table gives the greatest number of restricted hours each case can tolerate.
Each extra-power value is relative to that case's exact no-restriction recovery
minimum. The three anchors are 1.986386658 kW (cold), 1.093119782 kW (mild) and
0.568813152 kW (warm), rounded here.

| Additional power | Cold | Mild | Warm | Guaranteed in all three |
|---:|---:|---:|---:|---:|
| 0 W | 0 | 0 | 0 | 0 |
| 25 W | 7 | 7 | 6 | 6 |
| 100 W | 9 | 9 | 9 | 9 |
| 250 W | 13 | 15 | 17 | 13 |

With 23 restricted hours, the minimum ordinary caps are approximately 2.678 kW
in the cold case, 2.256 kW in the mild case, and 1.332 kW in the warm case.
Restricting all 24 hours defeats recovery in every case even when the
ordinary cap is set to the equipment's maximum. The cap applies through the
recovery deadline. The final four hours stay within the plant's equipment
envelope and adapt discharge to inventory. No aggregate feeder reservation is
inferred from the per-case caps.

## Boundary sensitivity and correction

The first frozen calculation imposed exact equality to a rounded deadline
inventory. In the mild and warm cases, restricting the final two recovery
hours then made the target unreachable by `2.5104e-10` and `3.0367e-10`
kWh of heat, respectively. These deficits follow from rounding the reference
stock upward. The verified exact-target result guarantees only one restricted
hour across all three cases at any of the positive margins in the table.

The next version applied the original `0.000001 kWh` terminal tolerance around
the *unrounded* reference stock at the deadline. The first 48-hour replay
stopped at hour 44 in the mild case. The fixed baseline command tried to drain
more heat than remained after reaching the lower edge of the band. The final
audit kept those recovery peaks and used observed storage to limit discharge
in the late phase. The heat pump supplied the balance of useful heat. Both
edges of all three accepted stock bands returned to the exact end-of-day
target under the revised late rule.

- [Exact-target calculation](../../../../successors/thermal-recovery-headroom-v1/README.md) and [verification](thermal-recovery-headroom-exact-verification.json)
- [Tolerance-band capture](../../../../successors/thermal-recovery-headroom-v1.1/results/study.json) and [first failed audit](thermal-recovery-headroom-band-audit-failure.json)
- [Late dispatch method](../../../../successors/thermal-recovery-headroom-v1.2/README.md) and [final verification](thermal-recovery-headroom-verification.json)

## Evidence and applicability

At each hour the backward calculation intersects viable stock ranges for
an ordinary hour and a restricted hour. A separate auditor checks weighted
stock bounds over every interval by selecting the largest admissible
weighted losses. Tight necessary cuts establish the minimum caps and adverse
placements establish the full-power exclusions. The final audit checked
72 exact minima, three full-power exclusions, 21,600 interval bounds, six
late band endpoints and 30 complete 48-hour plant trajectories. The largest
deadline stock difference between the rational model and plant replay was
`2.7e-15 kWh`.

The band capture replayed byte for byte on Python 3.11.16. The independent
audit ran on Python 3.12.14. Both used the same hash-pinned Gitless EN-04 and
EN-05 inputs and rejected an incorrect study hash. The capture uses the
same three nominal synthetic trajectories throughout. Weather and demand
errors, missed restriction announcements, equipment cycling, a shared feeder
and field-qualified tolerances remain open.

To reproduce from the EN-05 repository root with EN-04 beside it, use the
frozen pins recorded in the final verification receipt.

```sh
python3.12 -B tools/verify_thermal_recovery_headroom_band_export.py \
  --continuation-freeze-sha256 20069273ff3283cb8a2e56f41f111dec5a4dd4a13ffce996bcf473adf8346a95 \
  --band-freeze-sha256 2b47384b89c8777efac970263542d932672588a4cff58e69ae606f7bd21d2ecc \
  --band-study-sha256 813ddacb69e777e5c1e0f810210d9eff91cd0331cac4b579a18165a9ece1c598 \
  --replay-python "$(command -v python3.11)" --audit-python "$(command -v python3.12)"
```
