# Stateful thermal capability and information timing

The additive [EN05 successor](../../../../successors/causal-thermal-admission-v1/README.md) resolves all 72 registered alternatives: 66 feasible cap certificates and six complete infeasibility certificates, with no unresolved or execution-error cases. It independently consumes the immutable continuous-zone EN04 card, forcing and results without importing a parent model. The six original exact-service/observed-forcing cap classifications and endpoints match, and all parent/new kernel nesting checks pass.

The alternatives vary three information modes and four explicit recovery halfwidths on six reused authored forcing cases. All concern the same hypothetical physical asset and thermal-control group, not 72 independent devices, observations or capacities. The dedicated store remains disabled. The [protocol](../../../../successors/causal-thermal-admission-v1/protocol.json), [source contract](../../../../successors/causal-thermal-admission-v1/source-contract.json) and [derivation](../../../../successors/causal-thermal-admission-v1/reference.md) define the boundary.

## First result and its interpretation

Every mode observes its current starting temperature exactly. `observe_current` also observes current forcing before choosing useful heat. `commit_event_heat` chooses common heat first only during hours 18–20, retaining recovery recourse. `commit_all_heat` chooses common heat first in every quarter, including those ending at both recovery checkpoints. Future commands may use their future starting state; none is a whole-day predetermined action vector.

For a next viable interval [L,U], common heat across the current forcing box requires

`U-L >= beta*(F_high-F_low)`, where `beta=(1-exp(-H*dt/C))/H` and `F=H*outdoor+internal`.

For the boxed source cases, the unavoidable next-temperature span is approximately 0.0398006650033 K. A symmetric terminal band therefore needs halfwidth at least approximately 0.0199003325017 K. This local necessary bound explains all six negative cases: all-quarter commitment with halfwidth zero or 0.0199 C, for each of the three boxed regimes. Increasing the heating cap cannot repair that width obstruction. The full backward recursion separately establishes global feasibility for the remaining contracts, including comfort and both checkpoints.

The table gives certified minimum plant-electric event caps. Nonzero brackets exclude the lower endpoint, include the upper endpoint and have width 0.000099029541015625 kW. Standby is exactly 0.02 kW, including controls. Halfwidth changes both 44-hour and 48-hour service; it never resets state or silently relaxes the exact parent claim.

| Boxed regime | Observed or event-only commitment, all four halfwidths | All-quarter commitment, halfwidth 0 or 0.0199 C | All-quarter commitment, halfwidth 0.02 or 0.05 C |
| --- | --- | --- | --- |
| Mild | (0.274604949951171875, 0.2747039794921875] kW | Infeasible | (0.304907989501953125, 0.30500701904296875] kW |
| Cold | (1.037726593017578125, 1.03782562255859375] kW | Infeasible | (1.07367431640625, 1.073773345947265625] kW |
| Warm | 0.02 kW | Infeasible | 0.02 kW |

All nominal modes have identical brackets: mild/warm use standby and cold retains (0.874822998046875, 0.874922027587890625] kW. Event-only commitment matches the observed-forcing cap brackets in all 24 source/band comparisons. Matching brackets mean equality at this search resolution, not proof of equal exact optima or interchangeable policies. State-conditioned heat windows and information order still differ.

For the feasible all-quarter boxed contracts, certified endpoint arithmetic encloses the extra minimum event cap at approximately 0.030204–0.030402 kW in mild conditions and 0.035849–0.036047 kW in cold conditions. Warm conditions retain standby. These are alternative-model cap requirements, not measured demand reductions, energy savings or electricity prices.

The [data-only summary](../../../../successors/causal-thermal-admission-v1/results/summary.json) retains all 72 rows, six width obstructions, 682 cap queries and 170 final full kernels. It checks 39,372 information/service nesting relations at the common 13 kW baseline without rerunning a model. Nonzero recovery bands explicitly permit different terminal stocks, so no energy-efficiency contrast follows.

## What the consumer may use

`heat_window(solution,index,T,observed_current=None)` returns conditional mathematical heat intervals and symbolic formulas. It checks source identity, advertised upper-cap role, current-state domain and information order. It refuses a supplied current observation on committed quarters and requires it on observed quarters. A singleton can remain symbolically feasible while no finite-decimal inner command interval is certified. No actuator command is emitted.

A universal-domain refusal does not assert that every favorable revealed realization has no action. Its response explicitly scopes that distinction. The export also does not promise every electrical power below the cap: the fixed HP-first map has an auxiliary discontinuity and outdoor-dependent conversion. Fixed electricity with post-revelation HP/backup sharing is a different contract; the reference includes an authored one-quarter counterexample showing why the common-heat obstruction cannot be generalized to it.

## Verification and retained evidence

The [nine-file seal](../../../../successors/causal-thermal-admission-v1/freeze.json) preceded the first 72-case solve. Primary compressed/decoded output and the [independent report](../../../../successors/causal-thermal-admission-v1/results/independent.json) reproduce byte for byte on Python 3.12.14 and 3.11.16. The independent Taylor/Decimal130 method passes 417,228 comparisons with zero verification errors, including all negatives, six parent kernel parities and 24 mode descriptors. The primary uses Decimal100 exponential enclosures and exact-rational affine arithmetic. Neither imports the parent model; the checker imports no primary solver.

Before the seal, both runtimes passed 22 core tests, 14 mock-driver checks, 27 independent self-checks and 14,362 adapter comparisons. The [peer receipt](causal-thermal-prefreeze-peer-review.json) preserves the compact-diagnostic defect and its exact observed scope; the corrected checker rejects all original and type-substitution probes. The [selected-cap review closure](causal-offer-selected-cap-review-closure.json) distinguishes its earlier static finding from a probe executed only after the fix. No first main result was replaced.

The [native baseline](causal-offer-native-baseline.json) preserves 21 tests and all original verifier assertions over 1,920 rows and 774,144 Decimal asset intervals. A narrowly intercepted final writer checked equality to the existing historical receipt; the unmodified writing CLI was not invoked. All 64 protected file hashes, sizes and exact nanosecond strings remained unchanged. One FND envelope and three actual malformed-reference/digest refusals establish byte integrity separately. The [owner receipt](causal-thermal-admission-v1-verification.json) binds these checks.

## Remaining boundary

This is an exploratory mathematical study on reused invented worlds, with zero new empirical units. No new finite whole-horizon controller execution, market delivery, statistical availability, real equipment identification or energy optimum is established. The existing quantized-buffer EN05 interface remains unchanged and is not this capability's transport. No EN03 scheduler was modified.

Next, any whole-site consumer must preserve state, observation order, the complete disturbance set, service band, both checkpoints and the single physical-control identity. Physical use additionally requires measured parameters, sensing/actuator/cycling behavior and explicit authority. Source export and fresh-install execution remain storage-gated; no dependency, environment, publication or recovered-laptop merge was performed.
