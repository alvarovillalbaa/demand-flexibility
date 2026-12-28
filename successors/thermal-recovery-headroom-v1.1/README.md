# Arbitrary headroom withdrawal with the registered terminal-stock tolerance

The [exact-target capture](../thermal-recovery-headroom-v1/README.md)
excluded the two final restricted hours in the mild and warm
cases by less than one billionth of a thermal kWh. The narrow
deficit follows from rounding the archived baseline stock up
before imposing exact equality. This successor preserves that
result and applies the original plant's 0.000001 kWh terminal
verification tolerance to the unrounded archived recovery stock.

The backward interval is initialized to that accepted terminal
band, clipped to physical storage bounds. Its lower endpoint
is used in necessary weighted stock inequalities. Its upper
endpoint initializes the independent minimum-increment upper
bound. The same causal next-stock rule can finish anywhere in
the accepted interval. Extra-cap comparisons retain the exact
no-withdrawal anchors of the first study. The audit verifies the
selected tolerance and checks full trajectories, including the
original treatment prefix and the late baseline commands.

This is a numerical boundary sensitivity on the same fixtures.
Field tolerances, device cycling and weather errors remain outside
the statement.
