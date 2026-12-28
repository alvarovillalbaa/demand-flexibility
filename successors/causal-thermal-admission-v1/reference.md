# State, information and thermal-service admission

This opt-in EN05 contract consumes the immutable [continuous-zone EN04 model](../../../thermal-efficiency/successors/causal-zone-envelope-v1/reference.md). It changes information timing and explicitly varies recovery bands. It does not alter the producer, native EN05 buffer study, fixed-temperature graph or any first result. The [source contract](source-contract.json) binds all parent bytes and the six authored forcing identities.

The uncertainty sets are invented sensitivity assumptions, with no probability interpretation. All alternatives concern the same hypothetical `t2-heating-plant-001` and its original thermal-control group. Their capacities cannot be added. Retaining ancestry identifies overlapping control; it grants no device permission.

## Physical and temporal boundary

The zone equation is `C*dT/dt = H*(o-T)+g+q`, with C=5 kWh/K, H=0.2 kW/K, held useful heat q>=0 and quarter-hour holds. Let

`E=exp(H*dt/C)=exp(0.01)`, `a=1/E`, `beta=(1-a)/H`, `F=H*o+g`.

Then `T_next = a*T + beta*(F+q)`. Held segments are monotone, so comfort at both endpoints proves comfort throughout that segment. The assumption does not cover hidden within-quarter changes.

Temperature starts at 20 C, stays in 19.5–20.5 C for all 48 hours, and meets a declared band `[20-epsilon,20+epsilon]` at both 44 and 48 hours. Epsilon is zero in the parent contract. The nonzero values here are explicit service variants, not arithmetic tolerance. The 44-hour state is intersected with its band and future viability; it is never reset. Different terminal bands do not justify an energy-efficiency comparison.

The dedicated store remains disabled. The 35/30 C loop, native COP interpolation, 16 kW heat pump, 6 kW backup, flow limit and auxiliaries remain unchanged. With HP-first allocation,

`p(0,o)=0.02`; for q>0, `p(q,o)=0.22+min(q,16)/COP(o)+max(0,q-16)` kW.

Every positive heat command retains active auxiliaries. Under an electric upper cap P, available useful heat is `[0,M(o,P)]`; M is zero for 0.02<=P<=0.22, and for P>0.22,

`M=min(16,COP(o)*(P-0.22))+min(6,max(0,P-0.22-16/COP(o)))`.

Below controls demand there is no action. The full 13 kW cap saturates this fixed plant over its admitted COP map. Flow remains q/[4.18*(35-30)] kg/s. These are ideal modulating-device assumptions with no cycling, ramp, sensing or hydraulic validation.

## What can be known before heat selection

Every mode observes the current starting temperature exactly and knows nominal schedules and future uncertainty bounds. The realization of future forcing is unknown. The three modes differ only in whether current forcing is revealed before current useful heat is selected:

- `observe_current`: reveal it first in every quarter.
- `commit_event_heat`: select common heat first during event indices 72–79; reveal first elsewhere.
- `commit_all_heat`: select common heat first in every quarter, including those ending at both recovery checkpoints.

Future commands may depend on their own observed starting state. None of these is a command vector fixed for the entire day. Committing only during the event retains recovery recourse; it cannot inherit an impossibility theorem that assumes commitment at recovery too.

The distinction between decisions fixed before uncertainty and decisions adjusted after revelation is standard in adjustable robust optimization. The primary [Ben-Tal et al. paper](https://www2.isye.gatech.edu/~nemirovs/MP_Elana_2004.pdf), pp.1–3, explicitly distinguishes these information sets and their quantifier order. The scalar thermal recursions below are derived for this model; that paper supplies neither these coefficients nor physical validation.

## Exact interval recursion

For the next viable interval `[L,U]`, current state T and a revealed forcing realization, admissible heat is

`[max(0,(L-a*T)/beta-F), min(M(o,P),(U-a*T)/beta-F)]`.

This is an intersection with current reachability. Projecting a preferred temperature into the next kernel alone can request unreachable heat. Across the rectangular forcing box, monotone native COP gives the observed-forcing predecessor

`T_low=max(19.5,(L-beta*(F_low+M(o_low,P)))/a)`;

`T_high=min(20.5,(U-beta*F_high)/a)`.

These conditions encode `for every current disturbance there exists current heat`, followed by the same future obligation.

When one common q must precede current forcing, its interval becomes

`[max(0,(L-a*T)/beta-F_low), min(M(o_low,P),(U-a*T)/beta-F_high)]`.

Here the quantifiers are `there exists current heat for every current disturbance`. The state predecessor bounds above remain necessary, but a further condition is necessary and sufficient for their interval intersection:

`U-L >= beta*(F_high-F_low)`.

To see sufficiency, compare the two untruncated heat requirements: their difference is independent of T and is nonpositive precisely under this width condition. The state lower bound enforces capacity and the state upper bound enforces nonnegative heat. Combining the three inequalities makes the common interval nonempty. Failure makes it empty for every T, regardless of a larger heating cap.

Apply this rule backward at every committed quarter using that mode's own next kernel. Substituting the producer's observed-recourse future set would prove only a single committed step followed by recourse. It would not prove an all-quarter commitment policy.

## Sharp checkpoint obstruction and its limits

For each boxed source row, outdoor width is 2 K and gain width is 0.4 kW. Thus `F_high-F_low=0.8 kW`. From one current state and one common q, the possible next temperatures span

`beta*0.8 = approximately 0.0398006650033 K`.

A symmetric next checkpoint band therefore needs halfwidth at least approximately 0.0199003325017 K. This is a local necessary condition, not proof of global feasibility. Exact point recovery is impossible when that last quarter commits common heat before its nonzero forcing box. The 0.0199 and 0.02 C probes straddle this analytic obstruction; full recursion still determines global viability, comfort and event-cap requirements.

This is not a theorem about every fixed electrical-power contract. If HP/backup allocation may adjust after forcing revelation, fixed electricity can deliver variable heat. For example, take T=20, outdoor 9–11 C, gains 0.8–1.2 kW and total electrical power 0.72 kW. After 0.22 kW auxiliaries, conversion budget B=0.5 kW remains. Required heat is 0.6–1.4 kW, while variable compressor/backup sharing supplies any heat in `[B,COP(o)*B]`, whose upper endpoint is at least 1.675 kW. Choosing compressor electricity `(q-B)/(COP-1)` and backup electricity as the remaining budget can meet each realization. This authored algebraic counterexample uses post-observation allocation recourse and deliberately differs from the fixed HP-first rule. It is excluded from this study's modes.

## Numerical proof and query boundary

The primary implementation encloses the positive exponential at private Decimal100 precision using adjacent representable values and preserves rational dependencies until directed conversion. The [Python decimal reference](https://docs.python.org/3.12/library/decimal.html#decimal.Decimal.exp) documents correctly rounded exponential evaluation. The independent implementation instead uses an exact positive Taylor sum through term 59 plus a geometric tail, then directed Decimal130 reconstruction. Neither imports an EN04 model or the other implementation.

Inner kernels round restrictions inward and use the upper beta bound in width gates. Outer kernels round outward and use the lower beta bound. Initial membership in an inner kernel certifies feasibility; exclusion from an outer kernel certifies infeasibility. An inward width failure alone is not global impossibility. Arithmetic overlap remains unresolved. Cap search retains every query and both final certificates without a temperature/control lattice.

The public heat-window query verifies its context and selected kernel and enforces the information order. A state outside the inner set but inside the outer set is unresolved. An exact mathematical singleton may have no certified finite-decimal inner heat interval; retain its symbolic formula and numerical qualification rather than inventing a finite exact command. Queries emit no actuator commands and authenticate no telemetry or previous delivery.

The export is a collection of stateful capability alternatives, not freely dispatchable scalar electrical intervals. Native EN05's quantized thermal buffer, power schedules and probability fields are a different model and transport. Whole-site admission, finite-controller delivery, energy comparisons, identified equipment parameters and physical operation remain outside this result.
