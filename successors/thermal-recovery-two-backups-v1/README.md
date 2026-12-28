# Thermal recovery with two unavailable backup readings

The [one-outage study](../thermal-recovery-calendar-loss-v1/README.md)
found a common 22-slot booking calendar. The [protocol](protocol.json)
tests whether that calendar still matches every-hour booking with two
outages, and measures the price of allowing the outages to be separated.
It retains the 24 inherited cases, the capped thermal recovery model,
the exact-stock backup channel and the continuous power-meter error.

An outage is observed immediately before the affected command. If the
backup works, it can resolve ambiguous delivered-power readings. If the
backup fails, that command must use the meter alone to carry forward
exact stock. A shared calendar is fixed before recovery. The control
can adapt to the outages observed so far.

In the adjacent case, a second failure may occur in the next wall-clock
hour after the first. An unbooked next hour ends that opportunity.
In the anywhere case, the second failure may occur in any later booked
hour. Both cases include zero and one failures. Opening-stock sets are
computed by intersecting the feasible control states for each observed
branch. The independent audit enumerates all admissible failure patterns,
recombines histories with the same observations, and reconstructs the
interval projections.

Each calendar search preserves the all-hour guarantees with zero and
one failure. The inherited proof requires 22 specific slots for those
objectives. Enumerate every completion of those slots for each new target,
then verify the literal timetable and all exclusions. These are synthetic
information and service guarantees for the archived plant cases.

[Findings](../../docs/results/2026/12-04/thermal-recovery-two-backups-findings.md) ·
[Verification](../../docs/results/2026/12-04/thermal-recovery-two-backups-verification.json)
