# Maximum tolerable forcing-report error

This successor asks how much adversarial measurement error each of the 25
thermal-policy roles added by partial forcing information can tolerate. The
two channels are outdoor temperature and internal heat gain, evaluated
separately under the original event cap and the 13 kW comparison. The state
decoder variants have zero error and 2⁻²⁰ K error.

The immutable parent supplies the 576 role identities, the forcing profiles,
and the endpoint cohorts. Each role that changes from certified at half of
the signal halfwidth to obstructed with the signal hidden enters the search.
The ratio is the error bound divided by that signal's source halfwidth.
Every search uses the parent's full real forcing intervals and heat-command
lattice. The fixed grid spacing is 1/8192 of the signal halfwidth.

## Bounds

A report with a given error bound defines a posterior interval. As the
bound grows, every report available to the adversary at the smaller bound
remains available with a posterior that contains the smaller posterior.
Consequently, any policy valid at the larger bound can serve the smaller
bound. The predecessor used here checks every admissible report and
then chooses one command that serves its entire posterior. The independent
kernel checks the same condition by sweeping lower heat requirements at
each command ceiling. [Parent derivation](../noisy-forcing-v1/reference.md) ·
[Adjustable robust optimization](https://doi.org/10.1007/S10107-003-0454-Y)

The inner calculation guarantees a policy through each certified endpoint
for its state decoder. The outer calculation excludes every policy at and
beyond each refused endpoint, including policies with ideal state feedback.
Both bounds enclose the supremum of tolerable ratios. If a tested point lies
between the inner and outer proofs, both searches continue and leave the
point indeterminate. Endpoint feasibility at the continuous supremum
remains unresolved.

At a recovery checkpoint immediately after a committed quarter, let W be
the width of the allowed receiving temperature band, V the full heat width
of the reported forcing, U the full heat width of the unreported forcing,
and γ the one-quarter state gain in K/kW. For a ratio f in [0, 1], the
adversary can report a window whose corresponding heat width is U + f V.
An action shifts its successor interval without changing its width.
Feasibility requires γ(U + f V) ≤ W. The bracket for (W/γ − U)/V uses
both endpoints of the directed γ enclosure. A numerical refusal below its
lower endpoint proves that the spread condition alone is insufficient.
The spread condition allows any command translation and says nothing
about accessibility of the incoming state.

## Replay

Use the freeze SHA-256 from the [verification receipt](../../docs/results/2026/11-25/forcing-threshold-verification.json)
and both scientific artifact SHA-256 values with
`python3 -B successors/forcing-threshold-v1/run.py replay --freeze-sha256 HASH --study-sha256 HASH --audit-sha256 HASH`.
The runner reopens the parent inputs and compares every visited series
digest and verdict in the two numerical implementations. The implementations
share the bisection, source parsing and evidence encoding.

[Findings](../../docs/results/2026/11-25/forcing-threshold-findings.md)
