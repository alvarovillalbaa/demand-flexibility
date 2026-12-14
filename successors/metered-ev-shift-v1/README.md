# EV charging windows and peaks on a metered household

The study reconstructs gross demand from the two grid registers
and the PV register, then isolates the EV input register. It reads
four feeds from a [pinned producer archive](source-binding.json).
Measured input, derived background and modeled charging windows
remain identifiable. [Protocol](protocol.json) ·
[Original CoSSMic release](https://data.open-power-system-data.org/household_data/2020-04-15)

For a proposed gross cap L at hour t, available scheduled input
is the smaller of the EV rate limit and the positive part of
L minus background demand. The cap is feasible exactly when
each session's available total can meet its input energy.
Windows are kept disjoint and have fixed release and deadline.
The exact piecewise-linear calculation finds the smallest cap.

The evening objective gives unrestricted charger headroom to
off-event slots in its first solve, then fixes the best evening
cap and minimizes the full-day cap. A separate solve minimizes
the full-day peak directly. Extending an observed window changes
modeled availability and leaves the original AC energy fixed.

Replay from this directory using Python 3.11 or 3.12.

```sh
python3 -B run.py replay --freeze-sha256 "$(shasum -a 256 freeze.json | cut -d ' ' -f 1)"
```
