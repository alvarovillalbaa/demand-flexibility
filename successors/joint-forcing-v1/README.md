# Concurrent forcing reports for thermal flexibility

Let outdoor temperature have full width Wₒ and internal gain
have full width Wg. The maximal posterior windows after their
two reports have respective widths rₒWₒ and rgWg, where each
r is the error allowance as a fraction of that channel's
halfwidth. Every window position inside the source interval
can occur. The two positions vary independently. Clipped
reports at the boundaries have smaller posterior windows.
[Protocol](protocol.json) ·
[Earlier single-report thresholds](../forcing-threshold-v1/README.md)

For a fixed temperature state, a maximal posterior has a
hold-heat interval [L,L+D], with D = H rₒWₒ + rgWg and H
the thermal conductance. Erode each component of the target
set by [0,D] before translating by the heat lattice. At any
outdoor window start, the allowable command ceiling uses the
cold edge because the heat pump's coefficient of performance
is nondecreasing with outdoor temperature.

The primary implementation maps the positions of the maximal
posterior windows to an equivalent exact-forcing kernel after
erosion. The independent implementation partitions the outdoor
starts at electrical action thresholds and sweeps the complete
interval of lower holds in each region. The region includes
the limiting condition at its cold-side endpoint. Both preserve
the finite heat commands, feedback timing and recovery bands.

## Trading accuracy at a fixed total error

Let b be the warm outdoor bound, Vₒ = H Wₒ its heat-equivalent
width, and z = L − Lmin the lower hold measured from the warm,
high-gain corner of the source rectangle. The smallest outdoor
window start among reports with the same lower hold is

    b − Wₒ (rₒ + min(1−rₒ, z/Vₒ)).

The worst electrical cap at fixed L follows from this cold edge.
The other admissible decompositions of L can use all of its
commands. As rₒ increases at fixed total posterior width, the
expression is nonincreasing. Thus, for the equal heat-equivalent
widths in this cohort, placing more of the error on outdoor
temperature can only shrink the predecessor at fixed rₒ + rg.
Backward induction preserves the order. Rows with zero widths
are independent of the two errors.

For totals between one and two, the two extreme allocations
are exactly the single-report studies with error ratio rₒ + rg − 1.
The gain-only certified endpoint transfers to every allocation
at the corresponding total. The outdoor-only refusal endpoint
excludes every allocation at its corresponding total. At totals
at or below one, every heat window fits inside some maximal
posterior from an exact gain report, and its command ceiling
is at least as large as that single-report ceiling. This
transfers the exact-gain certificates even through changes
in the electrical action threshold.

The nine narrow-band checkpoint limits use the same posterior
width and the same range of lower holds. Their lattice penalty
therefore transfers to the joint-error total. Full-information
refusals also transfer from a matched role with an equal or
larger electrical cap. The remaining cases receive new
full-horizon calculations at both error allocations that
extremize the cap and along the equal-error diagonal.
[Recovery lattice argument](../forcing-lattice-obstruction-v1/README.md) ·
[Adjustable robust optimization](https://doi.org/10.1007/S10107-003-0454-Y)

The results apply to the registered synthetic thermal plant
and report contracts. Measured sensor performance and physical
operation need separate evidence.

Replay `run.py replay --freeze-sha256 HASH` using the
[verification receipt](../../docs/results/2026/11-25/joint-forcing-verification.json).
