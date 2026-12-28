# Partial observation before heat selection

Use the [source heat-lattice contract](../lattice-feedback-v1/reference.md).
Write `z=nu*(T-20)`, `D=K_next/gamma` and
`h(o,g)=H*(20-o)-g`. The step must put `z+q-h(o,g)` in
`D`. Revealed signals are exact. At every quarter that originally
committed heat before both sources of uncertainty, reveal either outdoor
temperature `o` or internal gain `g` before selecting a lattice command.
The unobserved coordinate still ranges over its full declared interval.
Other quarters retain full current forcing information. Only present
signals and the current state report can affect a command.

For a closed union and a hidden interval of heat-shift width `d`, let
`E_d(D)` contain every `y` with `y-[0,d]` contained in `D`.
Each component `[L,U]` becomes `[L+d,U]`. Empty pieces drop.
The continuous realized interval cannot cross a gap. For a fixed
revealed signal, the predecessor is therefore a union of these eroded
components translated by the lower hold at that signal minus each
admitted action. Then intersect these unions over the entire revealed
signal interval. This is the quantifier order
`for every revealed signal, choose one heat, for every hidden value`.

## Outdoor visible and gain hidden

Use `d_g=g_hi-g_lo`. For each outdoor value use the lower hold
`H*(20-o)-g_hi` and the full available action lattice at that outdoor
value. The known outdoor value determines the COP and power budget.
Reuse the original complete outdoor threshold partition with fixed
`g_hi` and targets `E_dg(D)`. Each closed threshold cell intersects
against every point in its hold interval. Limits from the colder side
retain their lower pre-threshold command ceiling.

## Gain visible and outdoor hidden

Use `d_o=H*(o_hi-o_lo)`. For each revealed gain the lower hold is
`H*(20-o_hi)-g`. Every command must be admissible at the colder
endpoint `o_lo`, since COP is nondecreasing. After eroding the target
by `d_o`, translate by the common cold actions, merge and erode the
result over the entire lower-hold sweep of the gain. The implementation
uses the original observed-forcing operator at fixed cold outdoor and
adds `d_o` to the gain coordinate. This is a coordinate transform for
the hold term with the exact cold action set.

## Comparing the two observations

When `d_o=d_g`, the first hidden-interval erosion is identical for
both channels. The remaining lower hold sweeps the same closed
interval in both cases. For outdoor observation the allowed action
set at each point of that sweep contains the cold action set.
Consequently outdoor observation contains the entire gain-observed
predecessor. It equals that predecessor if the action ceiling stays
constant across the outdoor range. Equality also holds at a step if
the union after hidden-interval erosion and cold-action translations
is connected. Its lower endpoint is then tested at the largest hold
with cold actions, and its upper endpoint at the smallest hold with
zero heat. Warm actions add shifts to the left only and cannot extend
that upper endpoint. With a disconnected union, additions may fill
gaps, and a complete threshold-cell calculation is needed. A synthetic
control tests this strict difference alongside the source comparisons.

Backward inclusion preserves the order of the two observations
through the horizon. The original common-command sets give lower
inclusions. Full current forcing gives the upper information order
by construction, even when a full-observation role at the same cap
was absent from the registered matrix. The source cases have equal
component widths in useful-heat units at every quarter. The order
also holds under the same state report specification and arithmetic
enclosures, since scaling, roundings, intersections and erosions
used at each node preserve set inclusion.

The inner recursion keeps the original worst-case report and
coefficient padding. A hypothetical selector uses the revealed signal
to form the full hidden hold interval. It chooses the first target
component and first exact lattice command containing that interval,
under the appropriate known- or cold-outdoor power ceiling. The
outer recursion uses the ideal state and the original coefficient
hull. Its exclusion is independent of the chosen inner selector.
Both compute the complete 0–48 h recursion with the 44 h state carried
forward. The exact-zero theorem is information independent on the
same rational witness path, so its old hold or obstruction is reused.
Point forcing and already revealed quarters are informationally
identical to their predecessor contract.

The distinction between robust decisions fixed before uncertainty
and decisions adapted to observations follows the standard adjustable
robust formulation. The exact lattice operators here are for the
declared scalar thermal problem. [Ben-Tal et al., 2004](https://doi.org/10.1007/S10107-003-0454-Y)
