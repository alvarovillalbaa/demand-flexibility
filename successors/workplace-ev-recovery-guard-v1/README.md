# Reserve recovery capacity for workplace sessions that have yet to arrive

Keep the 398 evaluated site-days, two session rates, two deadline
scenarios and four physical cap placements from the
[arrival-only study](../workplace-ev-arrival-dispatch-v1/README.md).
At each site the modeled cap uses earlier dates. Requests disclose
their energy and modeled deadline when they arrive.
[Workplace archive](https://doi.org/10.7910/DVN/NFPQLW)

Before 11:00, reduce the recovery cap used for planning by a fixed
fraction to leave room for later requests. Find the exact minimum
recovery cap that would serve all currently known sessions if the
event cap were set to its physical limit. Raise the planning cap to
that minimum if necessary. Then minimize the event cap, with the
already realized event peak as a floor. If the known sessions cannot
complete even with the true caps, maximize remaining service with
those caps. Release the reserve at 11:00 and replan the visible jobs.
The actual feeder and individual rate constraints apply throughout.

Compare six fixed fractions from zero to one half. Also evaluate one
selection made separately for each site and comparison arm using
earlier days only. Prefer fewer incomplete days, then less unsupplied
energy, then more complete zero-event days, then the smaller fraction.
On the first evaluated day at a site, use zero. Score each fixed
fraction on the current day before updating its history. The full
fixed-fraction sweep exposes trade-offs on the entire retrospective
cohort. The adaptive comparison uses the earlier-day choice.

The audit uses independent energy subset inversions at the planning
steps, reconstructs energy and peak from the executed slices, and
checks that adding future arrivals leaves the selected policy's
executed prefix intact. All per-day traces are temporary. The findings
apply to the registered replay and its assumption of known energy and
window closure at arrival.

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run_guard.py seal
python3.12 -B run_guard.py capture --csv CSV --freeze-sha256 FREEZE
python3.11 -B run_guard.py replay --csv CSV --freeze-sha256 FREEZE --study-sha256 STUDY
python3.12 -B audit_guard.py --csv CSV --freeze-sha256 FREEZE --study-sha256 STUDY
```
