# Thermal recovery when a missing stock reading arrives without warning

The same recovery-power enclosures suffice when the controller
learns about a missing reading only at its scheduled time.
Of 75 cases, **17 retain their exact minimum cap** and **52
retain their previous bracket of at most 1 mW**. The six cases
already infeasible with full power remain infeasible. Three
of those cases already failed with all readings present.
[Announced-outage comparison](thermal-recovery-missing-reading-findings.md) ·
[Exact outcomes](../../../../successors/thermal-recovery-unannounced-reading-v1/results/study.json)

| Heating case | Exact minima retained | Brackets retained | Infeasible cases | Restricted hours with 25 W extra | With 100 W extra | With 250 W extra |
|---|---:|---:|---:|---:|---:|---:|
| Cold | 6 | 17 | 2 | 6 | 8 | 12 |
| Mild | 6 | 17 | 2 | 6 | 8 | 14 |
| Warm | 5 | 18 | 2 | 5 | 8 | 16 |

Headroom is measured from each case's minimum with fresh stock
and no feeder restrictions. The common guarantees across all
three cases are **5, 8 and 12 hours** at those headroom levels.
Each guarantee covers every placement of the restricted hours
and every position of the single possible dropout.

The previous command must leave a viable continuation both
when the next reading arrives and when it is absent. In the
second branch, the controller executes a reserved command
without seeing the intervening stock or whether local clipping
occurred. When exact feedback resumes, it carries the largest
restriction budget consistent with the new reading. The 24-hour
service deadline, plant limits and terminal stock band are
inherited from the same three EN-04 simulations.
[EN-04 producer descriptor and payload hash](../../../../../thermal-efficiency/successors/thermal-response-exchange-v1/results/producer.json.artifact.json) ·
[Frozen EN-05 method](../../../../successors/thermal-recovery-unannounced-reading-v1/README.md)

The independent audit eliminates the two control requests
from the hourly viability constraints. It checks 2,034
commands shared by the two observation branches and replays
153 full trajectories in the inherited plant. The study also
reproduces byte for byte in a Gitless stage with networking
disabled. The earlier announced study found that losing the
reading raised the required cap in 52 cases and prevented
recovery in three more. Those outcomes hold in this study.
Exact readings outside the single outage and deterministic
clipping still underpin the result.
Sensor noise, repeated dropouts and performance with physical
equipment remain open.
[Verification](thermal-recovery-unannounced-reading-verification.json)
