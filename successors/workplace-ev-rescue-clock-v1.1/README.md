# Recovery timing when the restored window governs expiry

The [first timing study](../workplace-ev-rescue-clock-v1/README.md)
found a common limit at 11:06:06, set by the rule that an unmet
shortened deadline cannot be reopened. This follow-up changes that
rule. A session with residual work may open its remaining restored
window after the shortened end, up to the restored deadline and
within the recorded connection. All delivered charging, recorded
departures, restoration increments, feeder limits, individual rates
and roster information follow the first study. The alternative was
registered after reviewing that study's expiry result.

In the same affine cut solver, set the expiry clock to the restored
end. The executed trace still stops at the original modeled end.
Recompute all 272 resource clocks and independently check their exact
attaining flows and adjacent strict cuts. Check the two original
recovery times for agreement, since the earlier studies evaluated
them while the shortened windows were still open. Store aggregates
only. Actual continued connection and a field reactivation policy
remain unverified.

Use `run_restored.py seal`, `capture`, `replay` or `audit`. The replay
and audit require the study and method pins and the temporary CSV.
