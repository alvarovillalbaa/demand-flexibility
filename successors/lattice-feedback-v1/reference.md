# Backward heat-lattice feedback sets

Last updated: 2026-11-21

This derives one successor question without asserting a physical result.
The source [causal contract](../causal-thermal-admission-v1/reference.md)
allows each future command to use its own current starting state. Commitment
only withholds the current forcing before that command. The source constants,
caps, comfort interval, two checkpoint bands and all six forcing boxes remain.
All 72 contracts and older outcomes are exposed reused mathematical cases.

## Exact finite-action recursion

Write e=T-20, q_hold=H*(20-outdoor)-gain, a=exp(-1/100),
gamma=(1-a)/H>0 and nu=a/gamma>0. The held step obeys

    e_next/gamma = nu*e - q_hold + q.

Let K be a finite union of closed next-state intervals and D=K/gamma. For a
fixed available lattice0,Delta,...,M*Delta, define

    A_M = union over k=0..M of (D-k*Delta).

For observed forcing, z=nu*e is admissible when z-q_hold belongs to A_M for
every current forcing realization; the command may vary after observation.
For committed heat, first choose one k, then require the whole realized
z+k*Delta-q_hold interval to lie in D. These orders must remain distinct.
Finite-action membership also constructs a deterministic selector: choose the
first target component with an admitted integer k. It uses current permitted
information only; no future realization or tape label is an input.

For a continuous shift x in [l,u], a translated interval is contained in a
closed union exactly when it lies within one connected component. Erosion of
a component [L,U] therefore gives [L+u,U+l] for z-x membership, dropping empty
intervals. Committed recursion erodes each target component before translating
by commands; observed recursion merges command translates before erosion.
Checking only disturbance endpoints misses intervening holes and is unsound.
Intersect every predecessor with the current true service bounds. Held
trajectories are monotone, so node comfort contains the continuous trajectory.
The state at44h remains carried into the last four hours.

## Outdoor-dependent physical action ceilings

Observed heat availability depends on actual outdoor temperature through COP.
For each positive grid heat q, direct HP-first electricity is

    p(q,o)=0.22+min(q,16)/COP(o)+max(q-16,0),

with controls-only p(0,o)=0.02. Retain nameplate and water-flow limits too.
The source COP map is continuous, piecewise linear and nondecreasing. Hence
each grid command has an exact rational outdoor threshold for p(q,o)<=P.
Partition the outdoor interval at these thresholds. On each region M is
constant, and its q_hold range is a continuous interval. Erode A_M by that
range and intersect the resulting sets over every region. Closed limit sets
handle a threshold approached from below; admitting more heat exactly at the
threshold does not remove that limiting requirement. Zero-width boxes remain
point cases. No observed ceiling is replaced by the colder common ceiling.

There is an exact shortcut if A at the cold-endpoint M is connected. Its lower
boundary is most restrictive at cold/low gain, and the zero-heat upper boundary
at warm/high gain. Every intermediate shifted value remains within that same
connected cold action set; warmer action sets only add commands. The two
extreme inequalities are then both necessary and sufficient. A disconnected
cold action set must use the complete partition and erosion calculation.
For one target interval of width at least Delta, its command translates merge
directly to [L-M*Delta,U]; narrower components retain all discrete translates.

## Finite coefficients and bounded state reports

Enclose exact a by rational [a_lo,a_hi]. Let G enclose gamma, N enclose nu,
and n be the rational midpoint of N. For each next inner component [L,U],
the intersection over gamma in G of [L/gamma,U/gamma] is an inner scaled
component. The corresponding hull is an outer component. Signs are handled
by extrema of both positive-denominator endpoints, not by assuming L>=0.

The comfort domain gives |e|<=1/2. With a report e_hat satisfying
|e_hat-e|<=delta, the difference between exact nu*e and n*e_hat is at most

    r = (N_hi-N_lo)/4 + n*delta.

Shrink each inner scaled target component by r at both ends. Run the exact
finite-action predecessor for reported z=n*e_hat, divide by n, and erode each
reported-state component by delta. Every true current state in this final
inner set admits every report within delta and an allowed action that works
for the true decay and all unrevealed current forcing. The selector uses the
same shrunken target components; its command is one exact rational grid value.
The nonzero report branch allows rounding the exact model state to a dyadic
grid of spacing2delta. This is an authored representation bound, not a sensor
measurement, calibrated resolution or a statement of required hardware precision.

For the ideal-state outer recursion, use outer scaled targets and enclose each
component's inverse image over nu in N. This overapproximates every exact-state
grid strategy, including all strategies with the source observation order.
An excluded initial state is therefore a genuine ideal-lattice obstruction.
An inward failure with an outer inclusion remains unresolved; it cannot be
promoted to impossibility or blamed solely on physical quantization.

Round inner endpoints inward and outer endpoints outward to the registered
dyadic state grid after each step. This preserves inclusion and bounds integer
growth. Component/resource limits produce explicit unresolved results and
retain their completed prefixes. They never merge away a gap or drop a case.

## Exact recovery and evidence limits

The retained [rational recovery result](../rational-recovery-v1/reference.md)
states that, for rational held forcing and commands, exact20C at a checkpoint
requires every preceding held equilibrium to equal20C. A nominal source path
therefore admits an exact grid hold only when every q_hold is an available
lattice command. Otherwise the first off-grid/physical-bound row supplies an
obstruction for every such command sequence. A nonzero source rectangle admits
a rational interior forcing perturbation making q_hold off-grid; all other
rows can remain rational nominal values. This gives a valid path witness,
not a numerical state-tolerance argument. A state-independent admissible exact
hold survives decoder error because it does not use the reported state.

This successor must distinguish these global ideal-lattice obstructions from
implementation/arithmetic uncertainty and old parent-role absence. Independent
arithmetic must reconstruct complete sets and checks without importing the new
primary model. Shared source IO, rational primitives and written derivation
remain explicit. No fresh independent cohort, physical validation, statistical
availability, energy saving, optimal cap, sampled controller trace, hardware,
consumer admission, publication or recovered-laptop merge is established.
