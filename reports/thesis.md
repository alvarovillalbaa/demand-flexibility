# EN-05: service-preserving intraday demand flexibility in a discrete simulator

Last updated: 2026-11-04

The constrained controller reduced mean event-day peak by 51.15% relative to
the fixed no-intervention policy in the declared nominal synthetic distribution
(paired event-day 95% bootstrap interval 46.50–55.13%). All 60 nominal days met
service and terminal-state obligations. Whole-horizon energy change was zero
to numerical precision: this is load shifting, with recovery demand, rather
than evidence of energy efficiency. External validity has not been measured.

## Question and methods

The question is how much demand can move away from an event without losing
thermal service, unfinished jobs or charging energy. We compare reference-v1,
a causal activation rule, independent interval bounds, and temporal constrained
scheduling. The three asset classes use explicitly discrete, ideal equipment
with separate electrical/thermal energy and charging conversion losses. The
[model](../docs/references/model.md) defines all equations, limits and ownership.
No charging device is also represented as dispatchable storage.

Per-asset dynamic programming is exact on this finite action/state model. Four
cyclic coordinate sweeps compose the portfolio. The portfolio result is a
feasible heuristic, with no certificate of global optimality. An exhaustive
small-job enumerator checks the DP result independently. The pointwise and
temporal arms use identical inputs, objective and sweeps; only temporal coupling
differs. An independent trajectory gate rejects infeasible proposals, including
those from the pointwise arm, before execution. Rejected assets use a separately
checked reference fallback.

The fixed reference uses current weather/demand only, with earliest job and
charging completion. Treatment and reference share each complete exogenous
realization. Weather updates, communication loss, opt-outs, instruction delay
and new deadlines reveal only at event activation. An expired control offer
switches to the local reference from its actual state; future realized outcomes
are unavailable to the scheduler. The pre-event interval is included in energy
accounting, followed by 24 h after event end. Remaining service is reported at
truncation; a service failure never qualifies as successful shedding.

## Pilot and frozen experiment

[Pilot v1](pilot/analysis.json) has 9 distinct event-days and 288 attempts. It
exposed inadequate recovery in the initial rule. Its original source, ledger,
analysis and hashes remain intact; archived-source exact replay passed. The
rule was corrected before main freeze to resume local service immediately after
the event. The [deviation record](../docs/references/deviations.md) preserves this
decision and the sample-size calculation.

Pilot paired SD was 0.24686 in reduction fraction. An approximate 80% sensitivity
to a 0.10 effect required 48 days; main fixed 60 days, giving approximate 0.0892
sensitivity. The actual threshold uses the lower bootstrap bound and service
constraints. Pilot cases do not contribute to main estimates.

Main v1 froze its protocol, code, 60 distinct event-days and source archive
before execution. There are 20 days per regime and 36 held-out asset-mix days,
4 arms, and 8 conditions: nominal, correlated opt-outs, communication loss,
delayed instructions, changed departure, weather bias, depleted thermal
headroom, and simultaneous recovery. The main matrix contains 1920 scheduled
and attempted rows, zero unattempted rows, zero execution errors and no retries.
There are 60 independent synthetic day blocks; devices, intervals and stress
variants do not enlarge that count. Regime co-varies with 1/2/3-hour event length,
so their effects cannot be separated by this design.

CPU wall-clock execution was 24.90 s on the recorded local environment. No
provider/tool calls, purchased compute or labeling occurred. Electrical compute
energy was not measured. Exact replay is reproduction of these outcomes, not
independent replication. All raw outcomes remain in the compressed ledger.

## Outcomes

The nominal primary result passes the proposed 10% threshold within this
simulator. The mean peak reduction is 6.657 kW, compared with 5.657 kW for the
transparent activation rule. Both preserve service in all nominal cases.
The pointwise arm delivers zero reduction after the gate replaces invalid
proposals. It is a comparison of envelope semantics, not a competitive
unconstrained optimizer allowed to violate service.

Temporal coupling avoids a mean 111.35 seeded proposal violations per nominal
day relative to pointwise bounds (paired interval 110.37–112.33). These counts
include repeated thermal-state violations and are not independent samples.
All accepted plans pass deterministic constraints, regardless of arm. H2 is
therefore supported for proposal validity in this model; delivery robustness
under changed state is a separate result.

The nominal intertemporal controller has mean signed rebound of 7.389 kWh and
mean pre-event excess energy of −0.575 kWh. Negative pre-event excess means less
consumption than reference before the event; all periods remain in the ledger.
Mean total energy change is approximately zero. Worst recovery-period rebound
is 12.222 kWh. Mean post-event peak is 8.586 kW nominal and 11.917 kW under
simultaneous recovery. Event relief alone would hide these consequences.

Changed departure causes 20/60 intertemporal deliveries to fail service; the
reference, rule and pointwise-fallback arms each fail 12/60. The worst remaining
obligation is 2.0 kWh. Those physically impossible or late-service outcomes
remain failures, and all-condition service-qualified FND result estimates are
not reported as favorable averages. The other seven conditions preserve service
for the intertemporal arm; withdrawn offers can still fail requested reduction.

Nominal availability Brier score is 0.08173 for joint composition and 0.08772
for independent marginals. The paired difference, independent minus joint,
is 0.00599 with interval −0.00163 to 0.01596. H3 is inconclusive. For nominal
90% intervals, available-offer coverage is 96.67% joint and 91.67% independent;
actual delivered mean-response coverage is 91.67% for both. Five fixed
reliability bins and every stress-specific coverage appear in the analysis.
There are no nominal samples in the low probability bins; broad calibration
cannot be claimed from this narrow range.

Under the stronger correlated opt-out shift, available-offer coverage falls
to 73.33% joint and 41.67% independent. Under communication loss it is 60% and
0%; actual delivered-response coverage is 23.33% and 0%. These uncertainty
models describe declared participation, not all physical or communication
failures. They cannot support unconditional capacity promises.

Mean nominal reduction fraction is 45.95% for the standard mix and 54.61% for
the larger held-out mix. Regime means range from 44.75% to 54.74%. These are
descriptive subgroup results without independent multiplicity-adjusted claims.
Asset-class service and energy outcomes, controller failure denominators,
unrecovered obligations and worst-case recovery are all exported.

## Verification, use and limits

[Analysis](main/analysis.json), [comparison table](main/comparison.csv) and
[figure](main/peak-reduction.svg) reproduce from the frozen ledger. Independent
Decimal accounting checked 774144 asset intervals; maximum normalized residual
was 2.32e−14 against the 0.001 implementation gate. This verifies arithmetic,
not thermal physics. The 21 unit tests include duplicate controls, stale state,
time gaps, wrong units, interruption, losses, impossible fallback, tampering and
an exhaustive DP comparator. Six domain record schemas, 16 FND-01 envelopes
and a linked bundle passed their local checks.

The exported portfolio, schedule and delivery are useful as offline fixtures
for EN-03-style consumers. The included consumer checks file hashes, confined
paths and unique ownership. No adjacent repository was modified. EN-04's
optional higher-fidelity thermal import and FND-02/provider arms were not chosen.

All equipment, participation and weather are invented. There is no measured
meter boundary, occupant consent study, empirical building validation,
electricity-market eligibility, tariff saving, physical dispatch or product
qualification. The ideal buffer omits temperature-dependent envelope losses,
and the ideal chargers omit ramp/cycling dynamics. Jobs preserve their stated
interruptibility. Independent human scientific review is deferred by the user;
hosted CI and fresh installation are not claimed. A gitless source export ran
offline, reproduced both ledgers and CLI payloads, and removed its temporary
files. The next scientific action is permitted measured data and an independently
validated equipment model under a new frozen protocol.
