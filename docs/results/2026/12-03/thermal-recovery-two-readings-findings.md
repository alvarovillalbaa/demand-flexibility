# Thermal recovery during two unannounced reading losses

Allowing two missing hourly stock readings reduces the
guaranteed restriction budget by **one hour at every tested
cap**. Across the three synthetic heating cases, the common
guarantees with **25, 100 and 250 W** above the fresh-stock
minimum fall from **5, 8 and 12 hours** with one possible
loss to **4, 7 and 11 hours** with two.
[One-loss comparison](thermal-recovery-unannounced-reading-findings.md) ·
[Frozen two-loss method](../../../../successors/thermal-recovery-two-readings-v1/README.md)

| Extra recovery headroom | Cold case, one → two losses | Mild case, one → two losses | Warm case, one → two losses |
|---|---:|---:|---:|
| 25 W | 6 → 5 | 6 → 5 | 5 → 4 |
| 100 W | 8 → 7 | 8 → 7 | 8 → 7 |
| 250 W | 12 → 11 | 14 → 13 | 16 → 15 |
| Full plant power | 22 → 21 | 22 → 21 | 22 → 21 |

Both loss patterns give the same guarantees and the same exact
opening-stock intervals at every checked cap and restriction
budget. One pattern allows a single burst of length one or two.
The other allows the two absences to occur in separate parts
of the recovery window. Exact readings outside the outage,
known modeled heat demand and deterministic local clipping
remain part of the calculation.

The controller reserves the same commands across every still
hidden prefix and responds when an exact reading returns.
Heat service, the 24-hour recovery deadline and the terminal
stock band follow the pinned EN-04 producer. The audit
reconstructs the viability intervals from explicit clipping
branches and checks the reserved commands against the original
plant. Performance under measured sensor error, changing
loads and physical equipment remains open.
[Exact viability bands and trajectories](../../../../successors/thermal-recovery-two-readings-v1/results/study.json) ·
[EN-04 producer record](../../../../../thermal-efficiency/successors/thermal-response-exchange-v1/results/producer.json.artifact.json) ·
[Replay and audit](thermal-recovery-two-readings-verification.json)

To reproduce the receipt from the repository root, run
`python3.12 -B tools/verify_two_readings_export.py` with
`--replay-python` pointing to an existing Python 3.11 executable
and `--freeze-sha256` and `--study-sha256` set to the receipt pins.
