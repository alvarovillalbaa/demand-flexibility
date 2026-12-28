# Quantized hold policy and all-path scalar reachability

Last updated: 2026-11-21

The source RC model obeys C*dT/dt=H*(outdoor-T)+gain+q. Put
e=T-20,q_hold=H*(20-outdoor)-gain,and r=q-q_hold. A held quarter gives
e_next=a*e+(1-a)*r/H,a=exp(-1/100). No source physical constants change.
This policy does not use current temperature or a backward viability kernel.

Every quarter uses a conservative common heat ceiling valid at the cold
outdoor endpoint. Source COP is positive and nondecreasing,so that endpoint
maximizes electricity for every nonnegative heat. At q=0,electricity is0.02kW;
at positive q it is0.22+min(q,16)/COP+max(q-16,0). Invert that increasing
piecewise-affine expression,then intersect HP+backup and flow limits.
If the budget cannot pay active auxiliaries,only zero heat is allowed.
M=floor(ceiling/Delta) gives lattice values0,Delta,...,M*Delta. This common
ceiling can be more conservative than using an observed warmer COP.

Define Q(x)=Delta*clamp(floor(x/Delta+1/2),0,M),ties upward.
An observed quarter receives the exact current q_hold and selects Q(q_hold).
A committed quarter selects Q((q_min+q_max)/2) before current forcing.
Neither mode uses past state,future forcing or a sampled-tape identifier.
All these are authored mathematical sensing/actuation assumptions.

For observed forcing x in[q_min,q_max],the residual Q(x)-x is affine
with slope-1 between jumps. Its extrema in the closure therefore occur at
the endpoints or at quantizer jumps Delta*(n+1/2),0<=n<M. The right limit
is+Delta/2 and the left limit is-Delta/2. A left limit is relevant only
if the interval has points strictly below that jump;at a left-endpoint tie
the unavailable left limit must not be inserted. Clipping tails and M=0
are retained exactly. For a committed command q,its residual interval is
[q-q_max,q-q_min]. No negative hold requirement is silently treated as
feasible cooling:clipping to zero leaves its positive temperature error.

Because no command depends on past state and quarter rectangles are
independent,the lower and upper reachable scalar extrema closures obey
the same recurrence separately,using the corresponding residual extrema.
For each fixed held input,temperature moves monotonically toward its held
equilibrium. Bounding every node thus bounds continuous comfort as well;
the source44h/48h checkpoint bands are additionally imposed at their nodes.
An extremum strictly beyond a closed service bound implies an actual
violating path nearby even when a one-sided limit is not attained.

The primary encloses a by reciprocal positive-exp Taylor sums and geometric
tails. Each endpoint recurrence evaluates its affine map at the four corners
of the certified decay and previous endpoint intervals,then rounds outward
to128bits. Separate extrema enclosures distinguish certified containment,
demonstrated policy violation and arithmetic overlap. Zero-width exact
identities stay exact;no state is reset to20. The audit uses an alternating
signed exponential series and192bit states. It also reconstructs the primary
stream via separate integer numerator/denominator arithmetic,checking every
node and its complete tape hash. Shared source IO,RC derivation and rational
arithmetic do not constitute independent physical validation or formal proof.

The previous rational-recovery theorem concerned exact terminal equality;
it left positive bands unclassified and gave no practical error floor.
This successor analyzes one different,explicit finite policy without changing
those findings or classifying every possible controller. A refutation here
does not overturn an original real-control existence certificate.
The pending Decimal100viability-policy capture remains unexecuted.

[BOPTEST's primary KPI definitions](https://ibpsa.github.io/project1-boptest/docs-design/core_kpi.html)
separate temperature discomfort from energy and peak metrics. Here we compute
worst-case band containment,not BOPTEST's integrated discomfort or an energy
KPI. No BOPTEST runtime,emulator,measurement,weather or calibration is used.
No savings,market capacity,whole-site delivery,hardware or operating authority
is established by these invented source cards.
