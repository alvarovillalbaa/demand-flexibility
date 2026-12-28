# Energy and peak power during 24-hour heating recovery

With energy optimized at the smallest feasible peak, the cold and warm
cases use less recovery electricity than their archived baselines. The
mild case still needs at least **0.329 kWh** extra at its **1.093 kW**
minimum peak. At **1.366 kW**, 25% above the exact minimum, it can use at
least **0.168 kWh less**. The schedules preserve the original event
relief, meet the same hourly heat demand and match the baseline thermal
inventory after 24 hours.
[Frozen method](../../../../successors/thermal-recovery-energy-v1/README.md) ·
[Inherited peak limits](../11-28/thermal-recovery-deadline-findings.md)

| Heating scenario | Minimum peak (kW) | At minimum peak (kWh) | At 125% of peak (kWh) | At 150% of peak (kWh) |
|---|---:|---:|---:|---:|
| Cold | 1.986 | −0.071 to −0.070 | −0.416 to −0.373 | −0.471 to −0.431 |
| Mild | 1.093 | +0.329 to +0.330 | −0.313 to −0.168 | −0.623 to −0.448 |
| Warm | 0.569 | −0.328 to −0.295 | −1.408 to −1.275 | −1.891 to −1.806 |

Energy is the minimum 24-hour electrical use minus that of the paired
baseline. Negative values mean lower use during recovery. Energy
endpoints round outward and peak labels round to the nearest milliwatt.
The earlier peak-minimizing witnesses had signed recovery changes of
+0.001, +0.877 and +0.676 kWh in the cold, mild and warm cases,
respectively. They served as feasible initial schedules.
[Exact intervals and feasible schedules](../../../../successors/thermal-recovery-energy-v1/results/study.json)

The cold case at the minimum peak has identical exact lower and upper
endpoints. The mild case at that peak meets the 0.0001 kWh width target.
The other seven arms reached the 256-split limit. Their widths range
from 0.0317 to 0.1739 kWh and all their energy signs are resolved.
Convex relaxations account for store loss and bound every possible
hourly sequence of on and off states. Each upper bound uses a feasible
schedule with the original 0.20 kW difference between idle and active
auxiliary power.
[Protocol](../../../../successors/thermal-recovery-energy-v1/protocol.json)

The independent backward audit checked 1,947 leaves of the on/off
partitions, including 1,329 feasible relaxed leaves. The nine full
trajectories passed 432 hourly plant checks. The maximum absolute
deadline inventory discrepancy was 8.9 × 10⁻¹⁶ kWh thermal. The
isolated Python 3.11 replay matched every byte and the Python 3.12
audit verified the producer and consumer inputs. The 21 native
tests and the original 1,920-delivery verifier also passed.
[Verification](thermal-recovery-energy-verification.json) ·
[EN-04 producer](../../../../../thermal-efficiency/successors/thermal-response-exchange-v1/README.md)

The cases use authored weather known over the recovery window and
ideal hourly heat-pump modulation. Field performance under forecast
error, minimum cycling and equipment calibration remain open.

## Reproduce the verification

```sh
python3.12 -B tools/verify_thermal_recovery_energy_export.py \
  --freeze-sha256 3a2117bd902e6e2a09c2401b57f17e31278d897e5e45e6e2f415c51c0d51c98b \
  --study-sha256 982acd31f7370081a3d9e1d6daf881bb910c6de08af9bf0c9374b6983b758c18 \
  --replay-python python3.11 --audit-python python3.12
```
