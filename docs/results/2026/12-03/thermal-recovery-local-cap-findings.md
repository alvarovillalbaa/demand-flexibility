# Thermal recovery when feeder announcements are unavailable

In the three synthetic EN-04 heating cases, removing feeder announcements
leaves every exact EN-05 recovery power threshold unchanged. The supervisory
controller requests as much heat as the upper storage bound permits under
the nominal cap. The local plant clips that command to the actual cap and
uses the store to supply the remaining useful heat. The supervisor reads
the heat stored at the start of each hour. It receives neither delivered
power nor the allowed number of restrictions.

Over the 24-hour recovery window, 25, 100 and 250 W above each case's
no-restriction minimum still guarantee recovery with up to 6, 9 and 13 hours
at baseline feeder power, respectively, in any placement across all three
cases. Restricting all 24 hours still prevents recovery in each case at the
maximum equipment rating. The 48-hour service and final stock requirements
are the same as in the [announced-restriction study](../12-02/thermal-recovery-headroom-findings.md).

The audit compared exact worst-prefix stock from a forward recurrence with
independent weighted-loss calculations over 22,500 intervals. It agreed on
all 1,800 prefix minima, 72 power thresholds and three full-power exclusions.
For any one placement, the stock-only rule attains the largest safe stock
at each step. The transition increases with opening stock and leaves
enough room to reach the terminal band from above. This establishes that
the stock-only rule can meet every recovery threshold the informed policy
could meet. Those earlier lower bounds also apply when the controller has
less information.

The stock-only rule used more recovery electricity on 21 of the 30 matched
plant trajectories, the same on five, and less on four. The differences
ranged from −0.0444 to +0.3624 kWh. This comparison covers the archived
witness placements and the two implemented policies. The 30 replays all
reached the required end-of-day stock using the same state-aware late rule.

The study assumes exact hourly stock, known forcing, continuous heat
commands and local coordination of heat-pump clipping with storage
dispatch. Field operation, delayed or noisy stock readings, and feeder
limits varying within the hour remain open.

[Frozen method](../../../../successors/thermal-recovery-local-cap-v1/README.md) ·
[First result](../../../../successors/thermal-recovery-local-cap-v1/results/study.json) ·
[Verification](thermal-recovery-local-cap-verification.json)

Reproduce the two checks from the EN-05 repository root with EN-04 beside it.
The verifier stages hash-pinned source files without Git metadata and
rejects an incorrect study hash in both processes.

```sh
python3.12 -B successors/thermal-recovery-local-cap-v1/verify_export.py \
  --freeze-sha256 1b37dbefb6a7fe86810ce9f2535338f7a37708b1913dedecd395a5d7dc3ba8de \
  --study-sha256 648f1e4acec477a4d0332642a436bc3fcec371c0f215326cbeffcb20526d764e \
  --replay-python "$(command -v python3.11)" --audit-python "$(command -v python3.12)"
```
