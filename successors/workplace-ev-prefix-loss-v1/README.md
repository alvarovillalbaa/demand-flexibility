# When workplace EV charging shortfalls become unavoidable

Reuse the 398 scored site-days from the recovery-reserve study at
6.6 kW per session, with 15-minute shorter windows and the
after-event headroom arm. Keep its strictly earlier-day site cap
and selection histories. Compare the inherited event-aware policy
with no reserve, the earlier-day reserve selector and eager
earliest-deadline charging. The executed policies see requests
only as they arrive. [Workplace archive](https://doi.org/10.7910/DVN/NFPQLW)

At any cut in an executed trace, allow a hypothetical controller
to see all requests for the remainder of that day. Keep the
prefix fixed and allow all subsequent schedules that obey the
original physical caps. For any subset of requests, the required
remaining energy minus its deliverable energy is a lower bound
on the shortfall. The deliverable energy integrates the smaller
of the aggregate cap and the sum of the rates of sessions in
that subset that could be charging. The maximum over subsets,
including the empty subset, equals the minimum unavoidable
shortfall by the maximum-flow minimum-cut theorem. Expired unmet
obligations stay in the calculation.

This shortfall cannot decrease with time because constraints from
the prefix accumulate. For each trace, record its minimum at the
start of the day and at the event boundaries and end of the day.
When the minimum grows above its initial value, find the exact
infimum time when that happens. On each interval between arrival,
deadline, event and trace boundaries, each subset shortfall is
affine. Compute the first crossing exactly. Repeat with each
subset admitted only after all of its requests have arrived.
The difference between these times measures how long the model
could remain feasible with the arrived requests after the full
roster had lost feasible recovery.

Report aggregate timings and deficits, including the originally
feasible days that still finish incomplete. Keep the original
policy totals as checks. Preserve no per-session or per-site-day
outputs. The diagnosis uses hindsight and compares a hypothetical
recovery with the executed prefix on the archived modeled days.
Actual requests, feeder limits and field delivery remain unverified.

The audit uses direct energy integration at selected cuts,
monotonicity and binary search on the trace boundaries, then
checks all subset crossings in the bracketing interval. It also
checks trace and source-roster admission and reconstructs earlier
site caps and reserve choices.
