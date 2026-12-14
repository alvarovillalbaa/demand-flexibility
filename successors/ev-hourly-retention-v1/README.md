# EV thermal carry with hourly-varying retention

Use the same archived CoSSMic days and EV schedule directions as
the [fixed-retention study](../ev-thermal-retention-v1/README.md).
The coefficient may now vary each hour, shared by the recorded and
rescheduled trajectories. Test a fixed 0.75 reference, an hourly
0.625–0.875 band, and the full mathematical 0–1 domain. The bounded
band is a sensitivity case.
[Dataset](https://data.open-power-system-data.org/household_data/2020-04-15)

Let d be the carried difference in thermal state and u be the
difference in squared hourly power. With retention a the next
difference is a d + (1−a)u. The starting difference is zero for
every common opening. For a in [l,h], multiplication by a preserves
ordering in d. At the largest attainable incoming d, the expression
is affine in a. Select h if d is at least u, and l otherwise. By
induction, each resulting upper state is attainable by its entire
sequence of endpoint choices. Separate upper trajectories are
valid for gross and signed net power. Universal protection requires
both; a failure needs only one.

At fixed earlier choices, each repair constraint is convex in
the current fraction, because squaring an affine power is convex
and all retention weights are nonnegative. Its maximum over the
hourly retention sequences remains convex. Zero fraction passes
given a nonpositive worst incoming difference. A feasible fraction
and a positive difference at its immediate successor certify a
maximum on the inherited lattice. This repair requires daily
closing protection. Same-hour domination is also reported when
it suffices to certify the entire daily peak.

The audit re-decodes the meter chronology, evaluates both transitions
without using the selected endpoint, and reconstructs the witness
differences from products of later retention factors.

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run_hourly.py replay --freeze-sha256 <pin>
python3.12 -B audit_hourly.py --freeze-sha256 <pin> --study-sha256 <pin>
```

Thermal state is a proxy in kW². Opening temperatures, retention
bands and transformer readings were not calibrated in this study.
