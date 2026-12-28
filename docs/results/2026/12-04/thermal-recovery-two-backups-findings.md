# Two failed backup readings in the common thermal recovery calendar

The common **22-slot calendar, hours 0–21**, matches every-hour booking
under zero losses, one loss, two adjacent losses, and two losses anywhere.
It gives the **same exact opening-stock sets** as all 24 reservations in
all 24 cases. Every slot remains necessary when keeping the earlier
zero- and one-loss targets. The two later hours add no guaranteed
restricted hours in the registered cases.

## Losses at known command time

Each cell gives the minimum across the three modeled plants. A restricted
hour clips the available electrical input at the baseline level. The
outage of a booked stock reading is revealed just before the command.

| Headroom | Meter halfwidth | No outage | One outage | Two adjacent | Two anywhere |
|---:|---:|---:|---:|---:|---:|
| 25 W | ±50 or ±100 W | 6 | 6 | 6 | 6 |
| 100 W | ±50 W | 9 | 9 | 9 | 8 |
| 100 W | ±100 W | 9 | 8 | 8 | 8 |
| 250 W | ±50 W | 13 | 13 | 13 | 13 |
| 250 W | ±100 W | 13 | 12 | 12 | 11 |
| Full plant | ±50 or ±100 W | 23 | 23 | 23 | 23 |

Two separated outages cost one additional guaranteed hour relative to
two adjacent outages in three cases. With 100 W of headroom and ±50 W
meter error, the cold plant goes from 9 to 8 hours. With 250 W of
headroom and ±100 W error, the cold plant goes from 12 to 11 and the
mild plant goes from 14 to 13. At that last headroom and meter setting,
the warm plant guarantees 15 hours under either shape. Consecutive
outages refer to wall-clock hours. An unbooked hour between readings
prevents those two readings from forming a consecutive pair.

The earlier 20-slot reservation loses one hour in three cases under
two outages anywhere. With 25 W headroom under either meter error, the
mild plant drops from 7 to 6. With 250 W headroom and ±50 W error, the
warm plant drops from 16 to 15. The common minimum across plants can
hide these case-level reductions.

The separate audit derives its policy from the outage histories. It
groups histories by what the controller has observed so far, so commands
cannot depend on an outage that has yet to occur. It checks each
opening-stock set, all four calendars that include the 22 previously
mandatory slots, and all three calendar objectives. It evaluates 6,920
opening-stock entries across 120 case-calendar combinations. The producer's
thermal input and the consumer's replay remain bound to their archived
hashes. The guarantees apply to synthetic plants with exact opening
stock, exact available backups, a working meter, and the prescribed
notice timing.

[Protocol](../../../../successors/thermal-recovery-two-backups-v1/protocol.json) ·
[Exact output](../../../../successors/thermal-recovery-two-backups-v1/results/study.json) ·
[Verification](thermal-recovery-two-backups-verification.json)
