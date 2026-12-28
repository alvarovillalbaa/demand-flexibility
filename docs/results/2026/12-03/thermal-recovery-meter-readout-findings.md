# Delivered-power readings recover thermal stock without interior stock samples

With a delivered-power reading accurate to **±25 W** each hour,
all three synthetic plants preserve their exact-stock restriction
guarantees throughout 24-hour recovery without interior stock
readings. The common guarantees are **6, 9 and 13 hours** at
25, 100 and 250 W of feeder headroom. The earlier stock-only
comparison with two possible missing readings gave **4, 7 and
11 hours** at those same caps.
[Exact recovery and meter results](../../../../successors/thermal-recovery-meter-readout-v1/results/study.json) ·
[Two-loss comparison](thermal-recovery-two-readings-findings.md)

## Meter error that preserves every exact-stock restriction hour

Each entry gives the restriction hours followed by the attained and
excluded electrical error halfwidths in W. The first halfwidth
retains the case's exact-stock guarantee. At the second, the guarantee
drops by one hour within the tested controller class. The brackets
are adjacent on the 1 mW grid.

| Recovery cap | Cold case | Mild case | Warm case |
|---|---:|---:|---:|
| 25 W extra | 7 h, 34.720–34.721 W | 7 h, 42.209–42.210 W | 6 h, 114.582–114.583 W |
| 100 W extra | 9 h, 29.683–29.684 W | 9 h, 79.709–79.710 W | 9 h, 129.125–129.126 W |
| 250 W extra | 13 h, 53.445–53.446 W | 15 h, 38.665–38.666 W | 17 h, 39.696–39.697 W |
| Full plant power | 23 h, 153.084–153.085 W | 23 h, 388.730–388.731 W | 23 h, 236.705–236.706 W |

At the tested ±50 W error, the common guarantees are 6, 8 and
13 hours at the three added headroom levels. At ±100 W they are
6, 8 and 11 hours. Full modeled plant power retains the 23-hour
common guarantee at both tested errors.

## What makes the stock reconstructible

The model has two possible power outcomes for each command. When
local clipping changes the delivered heat, the two power levels
must differ by strictly more than twice the meter error. A reading
in one of the disjoint bands then determines the delivered heat
and the stock update, including the idle-to-active change in
electrical demand. Commands with the same clipped and unclipped heat
need no distinction. With limited headroom, spending power to make
the two readings distinguishable constrains which stock trajectories
the controller can follow.

The audit independently eliminated the command variable with open
and closed bounds, checked 1,384 opening-stock entries and all 96
meter probes, and replayed 24 full plant trajectories. The separate
native verifier checked 1,920 scheduled runs and their service outcomes.
[Method](../../../../successors/thermal-recovery-meter-readout-v1/README.md) ·
[Verification](thermal-recovery-meter-readout-verification.json)

The result assumes exact opening stock and known modeled heat draw,
and requires each power reading before the next hourly command. The
excluded radii apply to controllers that decode every effective clip
from that reading. Field meter calibration, delayed or missing power
reports, plant-model errors and controllers that carry multiple
possible stocks remain unverified.
