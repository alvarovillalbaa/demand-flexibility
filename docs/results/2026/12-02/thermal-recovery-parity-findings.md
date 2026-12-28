# Recovery energy parity needs about 107 W more in the mild heating case

The mild heating case needs a peak cap between **1.199869 and
1.200404 kW** to match the baseline's 24-hour recovery electricity.
That is about **107 W above** its physical minimum. The exact
bracket is **0.534 W wide** when rounded upward. Every feasible
schedule at the lower endpoint exceeds the recovery budget.
A verified schedule at the upper endpoint stays within it.
[Exact inverse brackets and witnesses](../../../../successors/thermal-recovery-parity-v1/results/study.json)

The cold and warm cases already meet the recovery energy budget
at their minimum physical peaks. At those minimum peaks, all
three cases save electricity over the **full 48-hour interval**.
The first 20 hours of the mild case save about 1.035 kWh,
including 0.723 kWh before the event and 0.312 kWh during it.
This covers the 0.329 kWh recovery rebound.
[Fixed-cap predecessor](thermal-recovery-energy-findings.md) ·
[Method](../../../../successors/thermal-recovery-parity-v1/README.md)

| Heating case | Physical minimum recovery cap, kW | 24-hour recovery electricity change at that cap, kWh | Full 48-hour electricity change at that cap, kWh |
|---|---:|---:|---:|
| Cold | 1.986 | −0.071 to −0.070 | −0.642 to −0.641 |
| Mild | 1.093 | +0.329 to +0.330 | −0.707 to −0.706 |
| Warm | 0.569 | −0.328 to −0.295 | −0.996 to −0.963 |

Differences are alternative minus baseline. Energy enclosures
round outward and the physical peak labels round to the nearest
watt. All paths preserve the original event, the hourly useful
heat and the baseline thermal inventory at hour 44. They then
resume the baseline commands. The full-interval difference adds
the fixed prefix to the optimized recovery difference.

## Counting the event and recovery together

The post-capture analysis counts hours 18–44, carrying the same
state into the event. In that window the mild case uses about
**0.017 kWh more** at the physical minimum peak. Its energy
parity cap lies between **1.101659 and 1.102194 kW**, about
**9 W above** the physical minimum. Cold and warm still reach
parity at their physical minima.
[Post-capture event-window calculation](thermal-recovery-event-window.json)

The mild inverse used nine signed peak queries and a complete
216-leaf on/off cover at the excluded endpoint. The audit
recomputed the lower bound with backward inventory propagation
and checked all six original budget witnesses with the full
producer plant. The additional event-window audit checked three
more trajectories and its lower cover has 231 leaves. The
read-only Gitless tree used inputs from both
`thermal-efficiency` and `demand-flexibility`.
[Verification](thermal-recovery-parity-verification.json)

These are authored heating scenarios with known weather, hourly
modulation and binary auxiliary costs. Compressor cycling,
forecast errors and real equipment performance remain open.

## Reproduce the verification

```sh
freeze=c05d0c05d738feb6c0f4b42a62e951504b9cc2d1d627b2bc18d32976758b1ac1
study=02e328af70284c2a8879c1a36bdfb10a5d0d7acd0b4ed6fd2ef6773751368931
python3.12 -B tools/verify_thermal_recovery_parity_export.py --freeze-sha256 "$freeze" --study-sha256 "$study" \
  --replay-python "$(command -v python3.11)" --audit-python "$(command -v python3.12)"
python3.12 -B tools/check_thermal_event_window_parity.py --study-sha256 "$study"
```
