# Workplace EV event capacity with and without advance charging

The [protocol](protocol.json) compares the best and worst service-feasible
remaining energy at the start of a two-hour event. Session windows and kWh
come from Asensio, Apablaza, Lawson and Walsh's public archive. The two
charging rates and event hours are authored comparison inputs.
[Harvard Dataverse release](https://doi.org/10.7910/DVN/NFPQLW) ·
[Source dictionary](https://github.com/asensio-lab/workplace-charging-experiment#data-dictionary)

For each session, the smallest event allocation leaves as much as possible
for the remaining post-event window. Feasible flow edges model slices of
simultaneously connected sessions. A maximum flow meets every event
allocation when feasible. For a subset of slices, the energy that must
fall inside that subset is the sum of session allocations left over
after using their headroom on all other slices. An infeasible cut must
certify that this energy exceeds the chosen cap times the subset duration.

Save the original CSV and archival TSV from the two public file URLs in
[source.json](source.json) locally. From this directory, run
`python3 -B run.py replay --csv PATH --tsv PATH --freeze-sha256 SHA256`
with the digest in the [verification receipt](../../docs/results/2026/11-25/workplace-ev-notice-verification.json).
Replay is offline with the two inputs. The repository holds aggregate
statistics and hashes.
