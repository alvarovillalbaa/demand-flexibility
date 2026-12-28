# Thermal rebound of EV charging schedules

Compare recorded gross hourly demand with the selected post-event
guarded schedules on the same 73 CoSSMic charging days. The hourly
schedules retain the original charging energy and respect electrical
peak limits. Apply a single-state thermal proxy with a loss input
proportional to squared gross power and a periodic daily state.
[Household meters](https://data.open-power-system-data.org/household_data/2020-04-15)

Let `a` be the fraction of thermal state retained over one hour.
For `0 ≤ a < 1`, the update takes `a` times the previous state
plus `1 − a` times that hour's squared power. Between hourly
updates, the corresponding first-order trajectory is monotone
toward the held input. The periodic peak is therefore the largest
of the 24 endpoints. At `a = 0` this equals maximum squared
power, and at `a = 1` the continuous limit equals mean squared
power.

Every periodic endpoint has a polynomial numerator and the same
positive denominator. Bernstein coefficients certify the sign of
peak differences over open dyadic intervals, with endpoints
governed by continuity. The independent audit reconstructs the
interval certificates by shifting the power basis directly.

Gross demand and signed net grid demand are evaluated separately
as loading proxies under a constant conversion from power to current.
The inputs omit neighbour loads, actual
phase variation, voltage, cooling stages, ambient temperature and
physical transformer identification.

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run.py replay --freeze-sha256 <recorded-pin>
python3.12 -B audit.py
```

[Protocol](protocol.json) ·
[Findings](../../docs/results/2026/11-26/ev-thermal-rebound-findings.md) ·
[Verification](../../docs/results/2026/11-26/ev-thermal-rebound-verification.json)
