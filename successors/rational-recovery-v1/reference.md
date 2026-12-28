# Exact RC recovery and the command representation

The [prepared finite policy](../finite-thermal-policy-v1/reference.md) already
contains an exact equal-quarter endpoint lemma. Its registered 576-slot capture
still requires storage clearance. This separate study reads the source contracts
as data and asks about the entire class of finite rational held-heat policies.
It does not run that policy, claim its missing results or change its protocol.

## Arbitrary positive rational holds

Let C,H>0 be the source constants, lambda=H/C, initial/target temperature T*,
and let every positive hold duration dt_j and held outdoor/gain/heat value be
rational. The held equilibrium theta_j=outdoor_j+(gain_j+q_j)/H is rational.
Write r_j=theta_j-T*. On one interval,

```
T_next-T* = r_j + (T-T*-r_j)*exp(-lambda*dt_j).
```

With initial T=T*, unroll N intervals. Put R_j=sum_(k=j+1)^(N-1)dt_k and
D=sum dt_j. The final deviation is

```
-r_0*exp(-lambda*D)
+sum_(j=0)^(N-2) (r_j-r_(j+1))*exp(-lambda*R_j)
+r_(N-1).
```

All arguments -lambda*D,-lambda*R_0,...,-lambda*R_(N-2),0 are distinct rational,
hence algebraic, numbers. The linear-independence form of the
[Lindemann-Weierstrass theorem](https://isa-afp.org/entries/Hermite_Lindemann.html)
therefore makes final deviation zero exactly when every rational coefficient
is zero. This forces r_0=0 and then every successive r_j=0, equivalently
theta_j=T* in every interval. The recurrence then keeps T=T* throughout.

This uses the entry's distinct-argument linear-independence statement, not an
incorrect assumption that commensurate arguments are integer-linearly independent.
The [Popescu abstract](https://arxiv.org/abs/2306.14352v2) states the same general
exponential independence. No local Isabelle build or formal verification of
our recurrence, software or thermal application is claimed.

The argument is pathwise: an adaptive controller may use its past state, but
each emitted literal rational is still a rational coefficient on that realized
path. Unequal rational dwell durations do not remove the obstruction. A symbolic
real actuator decoder can escape the class: after an offset r=1 over one
quarter, a second equilibrium offset -exp(-1/100) cancels exactly. That offset
is not rational. This is a mathematical contrast, not an implemented actuator.
Changing H/C over time, non-held controls, irrational forcing or non-rational
time decoders is outside the theorem. The original discrete energy-buffer SDK
is also a different model, so no impossibility is transferred to it.

## Apply only to exact-zero service

For the source quarter-hour card, T*=20 C,C=5 kWh/K,H=0.2 kW/K. Exact terminal
20 C at 48 h alone forces the entire 192-quarter path to hold 20 C, including
the 44 h checkpoint. No state reset or later rational cancellation can repair
an earlier nonzero equilibrium offset. This theorem supplies no positive lower
bound on a nonzero endpoint error. Arbitrarily small nonzero deviations are
compatible with it. All positive-band contracts remain unclassified here.

We analyze every rational realization inside each published forcing rectangle,
allowing arbitrary finite rational heat representations. This includes the
registered finite tapes but is not their execution and is not an all-real
forcing result. Positive certificates concern this mathematical controller
class; they do not prove that the prepared Decimal100 policy selects the hold.

The only possible command on a realized exact-recovery path is
`q_hold=H*(20-outdoor)-gain`. At an observed current quarter it is a rational
causal command. At a committed quarter, two rational corner realizations with
different forcing H*outdoor+gain require different q_hold. One common command
cannot serve both. Unlike the earlier real-control checkpoint obstruction,
this representation argument can rule out event-only commitment even when
all later quarters have recourse. The source real-control certificates retain
their own meaning and are never relabelled.

For an observed or zero-width quarter, holding is possible iff heat is
nonnegative and within HP+backup/flow limits and its electrical power fits.
The fixed monotone COP table and decreasing required heat make cold/low the
worst electrical corner; warm/high gives the minimum required heat. Verify
all 192 quarters. A negative hold heat is a heating-only obstruction, never
clipped to zero. HP-first electricity is 0.02 kW at q=0 and
`0.22+min(q,16)/COP(outdoor)+max(q-16,0)` for q>0; active auxiliaries remain.

These conditions are necessary by the endpoint theorem and sufficient by the
constant-20 C rational hold policy, under the specified information and rational
forcing domain. The event uses the stored source cap upper endpoint for capped
roles and 13 kW elsewhere; baseline roles use 13 kW everywhere. Missing parent
cap roles remain unavailable. The 72 contracts yield 144 role records, including
all positive bands and six original parent negatives, without recomputing a cap
or importing an original solver.

## A rational decay can invent exact cancellation

For two equal quarters with equilibrium offsets [1,-a0], a rational surrogate
decay a0 returns exactly to target. With the analytic a=exp(-1/100), the true
deviation is `(1-a)*(a-a0)`, which is nonzero for every rational a0. Two authored
surrogates illustrate this distinction. The primary encloses a using a positive
Taylor series for exp(1/100), a geometric tail and reciprocals. A separate
alternating series for exp(-1/100) audits the resulting error intervals.
These are mathematical numerical bounds, not physical temperature uncertainty.

Twelve normal-form fixtures include nonuniform times, exact holds, sign changes
and a tiny nonzero excursion. The independent audit unrolls an exponential-
polynomial dictionary instead of using the explicit tail formula. Source power
admission is independently checked through budget-to-heat inversion and all
rectangle corners. The implementations share source IO and written assumptions;
neither constitutes independent physical validation or a formal proof assistant.

The large capture remains pending under its original storage gate. No trace,
claim or failure file is created there. The native verifier is run through a
read-only writer interception that checks its exact historical destination and
receipt equality before suppressing the write. Physical feasibility, positive-
band delivery, energy savings, whole-site admission and hardware authority
remain separate open questions.
