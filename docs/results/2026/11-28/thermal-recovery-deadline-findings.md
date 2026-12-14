# Restoring thermal inventory by the end of the recovery window

The three authored heating offers preserve their event relief and
can match the baseline thermal state within **24 hours** at peak
electrical powers of **1.986 kW** (cold), **1.093 kW** (mild) and
**0.569 kW** (warm). Each minimum is more than 50% below the
archived treatment peak over the same window. The matching
deadline is hour 44, and the remaining four hours use the
archived baseline commands.
[Original heating offers](../../../../successors/thermal-offer-exchange-v1/README.md) ·
[Pinned EN-04 plant response](../../../../../thermal-efficiency/successors/thermal-response-exchange-v1/README.md)

| Heating scenario | Archived treatment minus baseline store at 24 h (kWh thermal) | Archived treatment peak (kW) | Minimum absolute peak (kW) | Signed rebound at that minimum (kWh electrical) |
|---|---:|---:|---:|---:|
| Cold | +5.000 | 4.132 | 1.986 | +0.001 |
| Mild | +1.880 | 2.846 | 1.093 | +0.877 |
| Warm | −0.052 | 2.171 | 0.569 | +0.676 |

The original offers guarantee their terminal state at hour 48.
Their 24-hour recovery energy was **+2.283, +1.856 and +0.915
kWh electrical**, respectively. The new witnesses preserve
hourly useful heat and give an explicit match at hour 44.
Their electrical energy is the value of the attaining peak
schedule.

| Deadline after event (hours) | Cold added power (W) | Mild added power (W) | Warm added power (W) |
|---|---:|---:|---:|
| 1 | 393.247 | 992.481 | 598.911 |
| 2 | 197.087 | 496.824 | 299.293 |
| 6 | 65.980 | 165.667 | 99.308 |
| 12 | 32.147 | 80.655 | 48.305 |
| 24 | 15.172 | 200.000 | 200.000 |

This second comparison adds a constant allowance to each
contemporaneous baseline hour. In the mild and warm scenarios,
the final interval includes baseline hours when the heat pump
is off. The extra pump and fan power when reactivating the unit
is 200 W. The minimum allowances at 24 hours sit at this threshold
to the displayed precision. Since each deadline has its own
baseline store and hourly power profile, the required margin can
increase as the deadline moves later.
[Exact schedules and lower certificates](../../../../successors/thermal-recovery-deadline-v1/results/study.json)

The audit certified **144** exact minimum caps, rechecked them
by propagating reachable stock backward, and ran the independent
plant model over **6,912** hourly steps. The largest difference
between a predicted and replayed deadline stock was
4.5 × 10⁻¹⁵ kWh thermal. An isolated replay matched the exact
result byte for byte.
[Method](../../../../successors/thermal-recovery-deadline-v1/README.md) ·
[Audit](../../../../successors/thermal-recovery-deadline-v1/results/audit.json) ·
[Verification](thermal-recovery-deadline-verification.json)

These are deterministic bounds for known, authored forcing and
hourly heat-pump modulation. The 24-hour state match and the
lower peak depend on that equipment and forecast model. Field
service, minimum cycling and actual recovery under uncertain
weather remain open.
