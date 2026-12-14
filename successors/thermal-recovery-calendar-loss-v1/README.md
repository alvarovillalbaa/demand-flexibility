# Thermal recovery when a reserved stock read fails

This retrospective sensitivity analysis reuses the 24 registered plants, feeder caps and meter error levels from the [fixed-calendar study](../thermal-recovery-fixed-calendar-v1/README.md). It allows at most one scheduled backup read to fail. The bounded-error delivered-power meter continues to operate. Exact stock reconstruction remains required through terminal readback. A reserved backup at index `i` would read stock at the end of hour `i`. Hour indices are zero-based.

If the outage is known before recovery, each possible omitted slot defines an ordinary fixed calendar. Intersect their viable opening-stock unions, including the no-outage calendar. If the controller learns availability immediately before the affected command, the backward step at a reserved hour must be viable under both announcements. For a working channel, apply the booked command set and carry the outage budget into the continuation. For a failed channel, apply the unbooked set to the no-outage continuation. Intersect the two resulting stock sets because the command can depend on the announcement. At unreserved hours, carry the outage budget without branching on availability.

When availability is learned after commanding, an ambiguous effective clip can fail exact reconstruction while an outage remains possible. Along the no-outage history a guaranteed controller must therefore always choose commands that the power meter alone can disambiguate. A meter-only policy attains the resulting bound under every allowed outage sequence.

Booking every hour bounds the guaranteed restriction hours for any fixed calendar. The optimization requires every case to attain that bound with pre-command notice and to retain its original no-outage guarantee. Leave-one-slot-out calculations certify mandatory hours. Search covers remaining calendars in order of increasing cardinality. The independent audit eliminates the command variable, recomputes all three notice comparisons, and checks the mandatory hours and the smaller candidate space. The calculator was exercised on these inherited scenarios during technical preflight before the sealed capture.

The model assumes exact opening stock and immediate exact backup readings when available, known hourly heat draw, no loss of the power meter, and at most one failed backup. Field validation, correlated read failures, late readings that are eventually delivered and delayed state reconstruction are outside this result.

[Findings](../../docs/results/2026/12-04/thermal-recovery-calendar-loss-findings.md) ·
[Verification](../../docs/results/2026/12-04/thermal-recovery-calendar-loss-verification.json)
