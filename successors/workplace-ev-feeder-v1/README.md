# Workplace charging under a shared outside-event cap

The [protocol](protocol.json) extends the
[event-only study](../workplace-ev-notice-v1/README.md) with coupled
charging capacity in every slice of each recorded site-day. Include
the screened events' eligible neighboring sessions even when their
windows never overlap 09:00–11:00. The reference is the minimum
uniform charging-only cap capable of serving the entire admitted day.
Compare the event peak with that same cap available outside the
event window, then permit 25% extra capacity outside the event.
[Workplace session release](https://doi.org/10.7910/DVN/NFPQLW)

Each session supplies its required watt-seconds to a flow graph.
Capacity to a time slice equals its duration multiplied by the session
rate. Slice-to-sink capacity equals its duration multiplied by the
shared cap used in that slice. Any feasible continuous charging schedule
induces such a flow by integration. Any saturating flow gives a feasible
schedule by spreading each allocation uniformly over its slice.

A flow shortfall gives a subset of slices whose aggregate headroom
falls below the energy forced into those slices. An independent check
uses subsets of sessions instead. A subset with `n_j` simultaneously
active sessions in slice `j` can receive at most the slice duration
times `min(slice_cap, n_j * session_rate)`. The complete set of these
inequalities is sufficient as well as necessary. With a cut's session
subset fixed, the least cut cost chooses independently whether each
slice contributes its shared cap or its total outgoing session capacity.

Results retain no session data or site-day identifiers. Obtain the
two local inputs listed in the [parent source manifest](../workplace-ev-notice-v1/source.json)
and use the freeze value from the
[verification receipt](../../docs/results/2026/11-25/workplace-ev-feeder-verification.json).

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run.py replay --csv CSV --tsv TSV --freeze-sha256 SHA256
```
