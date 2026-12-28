# Arrival-only workplace charging dispatch

Replay the same 414 admitted site-days in time order at each site.
The first day supplies history. Before each later day, fix the modeled
cap to the largest earlier day's minimum whole-watt uniform cap for
that site and per-session charging rate. Compare the uniform cap with
25% headroom before, after, or on both sides of 09:00–11:00. The event
cap always stays at the historical reference. Compare recorded ends
with ends advanced by 15 minutes. [Workplace archive](https://doi.org/10.7910/DVN/NFPQLW) ·
[Deadline reserve](../workplace-ev-deadline-reserve-v1/README.md)

The eager policy allocates current power by earliest deadline until a
session finishes, a deadline or cap boundary arrives, or a new session
arrives. The event-aware policy computes the smallest event cap that
could still finish every currently known session. It includes any
already realized event peak as a floor and uses the same physical
limits. If the current requests cannot all finish, it uses the full
physical cap and maximizes the remaining energy delivered. Both policies
use only requests revealed up to the current arrival. They know each
arriving session's full energy and modeled deadline at that moment.

For comparison, solve the exact full-roster minimum event cap under
the same physical limits. Count all policy decisions and failures on
the evaluated days. A zero-event success requires every session to
finish. The auditor independently computes the oracle with subset cuts,
checks every executed energy ledger, checks the replanner's event cap
at each arrival, and reruns both policies on every truncated arrival
prefix to check invariance to future requests. All traces are transient.

This is an offline replay of dated archived sessions. Test days come
from an event-overlapping cohort and do not measure observed driver
preferences, feeder capacities or the prospective accuracy of requests.

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run_online.py seal
python3.12 -B run_online.py capture --csv CSV --freeze-sha256 FREEZE
python3.11 -B run_online.py replay --csv CSV --freeze-sha256 FREEZE --study-sha256 STUDY
python3.12 -B audit_online.py --csv CSV --freeze-sha256 FREEZE --study-sha256 STUDY
```
