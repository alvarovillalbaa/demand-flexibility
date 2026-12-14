# Tolerance-band headroom with a feasible post-recovery continuation

The [v1.1 capture](../thermal-recovery-headroom-v1.1/README.md)
retains the original event, recovery limits, useful heat, and tolerance-band
peak calculations. Its first full-plant audit failed in the mild case at the
first late interval. The fixed baseline discharge emptied a store that now
contained slightly less heat. The failure and first capture are retained.

This successor keeps every v1.1 recovery peak and certificate. After the
recovery cap ends, discharge uses the smaller of retained inventory times
discharge efficiency, useful heat demand, and the discharge power limit.
The heat pump supplies the balance. Auditing the two endpoints of the
deadline band suffices for storage and heat limits because retained
inventory and discharge are monotone in starting stock. Plant replay
checks the treatment prefix, causal recovery witnesses, and late commands
through hour 48 with the original plant tolerances. The recovery power
guarantee applies to hours 20 through 43. The late continuation uses the
existing equipment envelope.

The calculation assumes known synthetic forcing, timely restriction
signals and continuous heat commands. It establishes no weather, metering,
cycling, aggregate dispatch or field tolerance guarantee.
