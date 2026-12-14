# Lattice obstruction at a recovery checkpoint

A receiving checkpoint with band width (W) K can contain a successor
interval of heat width at most (W/γ) kW, where (γ) is the quarter-hour
thermal gain. Let (U) be the full heat width of the hidden forcing,
(V) the full heat width of the measured forcing, (f) the measurement
error in units of the signal halfwidth, and (Δ) the heat-command quantum.
In the continuum of maximal report windows, the unadjusted lower heat
requirement traverses a continuous interval of length (s=V(1-f)).
The acceptable translation at any given report has width
(w=W/γ-U-fV).

Fix the incoming temperature. Allow every command on the infinite
lattice so that electrical caps and nonnegative heat can only strengthen
an obstruction. If (w<0), even one posterior cannot fit. If
(0≤w<Δ), the translated intervals are disjoint and separated by open
gaps of width (Δ-w). A continuous traversal of length (s) must lie
entirely within one such interval to serve every report, so it requires
(s≤w). At (w=Δ) the translated intervals touch and the infinite
lattice has no gaps.

When (W/γ<U+V), (s>w) at every ratio. Even ideal indoor-state
feedback therefore requires

    f ≤ (W/γ − U − Δ) / V.

This ceiling is exactly (Δ/V) lower than the successor-spread bound.
Within the relaxed one-step problem with arbitrary incoming temperature
and all integer lattice commands, the bound is sharp. It is a necessary
condition for the original horizon with its finite electrical cap,
allowed temperature range and recovery constraints. Equality in the
relaxed calculation does not certify an original policy.

The analysis derives directed rational endpoints from the parent decay
enclosure. An independent exact-rational control constructs translated
intervals for a finite toy lattice and checks touching, gaps, and empty
posteriors. The 25-role table retains all source roles and both channels,
including roles where this local obstruction does not apply.
