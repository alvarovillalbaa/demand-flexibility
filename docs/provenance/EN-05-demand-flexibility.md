# EN-05 — Intraday flexibility and controllable demand

| Field | Specification |
|---|---|
| Proposed repository | `demand-flexibility` |
| Status | Research specification; proposed, unexecuted |
| Source intent | Intraday flexibility and controllable demand |
| Primary output | Flexibility-envelope SDK, counterfactual benchmark, and thesis |
| Required portfolio contract | FND-01 `research-contracts` schemas |
| Independent user | Energy manager, aggregator researcher, or flexible-load developer |

## 1. Question and project boundary

How much electrical demand can be shifted or reduced over an intraday horizon while preserving the service that each load must deliver? The project estimates, composes, and evaluates feasible flexibility, including recovery/rebound and uncertainty. It differs from EN-04's local thermal-physics work and EN-03's whole-site energy scheduling: this repository supplies the demand-side capabilities and verifies their delivered effects.

Treat load shifting, load shedding, and energy efficiency as separate outcomes. A lower event-window peak may be followed by a larger recovery peak. A lower electricity bill can coexist with greater total consumption. A load that fails to complete its job has not necessarily supplied acceptable flexibility.

The US Department of Energy describes building automation and thermal storage among demand-flexibility technologies. This supports using such assets as research cases, not a claim about eligibility, revenue, or rules for any electricity market. BOPTEST offers complementary building-control metrics and an API for controlled simulation. [E-S12](https://www.energy.gov/cmei/femp/federal-demand-flexibility) [E-S10](https://ibpsa.github.io/project1-boptest/docs-design/core_kpi.html) [E-S11](https://ibpsa.github.io/project1-boptest/docs-userguide/api.html)

The source includes a ranking marker “3” without a scoring definition. Do not interpret it as an approved delivery sequence or a quantitative performance objective.

## 2. Hypotheses and estimands

- **H1, useful flexibility:** a constrained controller reduces event-window peak demand relative to the preregistered no-intervention baseline while meeting service obligations. A proposed **10% reduction** is the initial practical-effect threshold, not an expected capability.
- **H2, rebound-aware composition:** an intertemporal flexibility model produces fewer service/recovery violations than independent per-interval power bounds when both are asked to deliver the same requested flexibility.
- **H3, aggregation uncertainty:** a correlation-aware portfolio estimate is better calibrated than a sum of independent asset estimates under shared weather, occupancy, or communication disturbances. If the independent approximation is adequate within the tested envelope, report that result.

The primary estimand is the paired change in event-window peak power relative to an explicitly defined counterfactual under the same exogenous scenario. Secondary estimands are curtailed/shifted energy, rebound energy, new post-event peak, deadline completion, thermal-service violations, availability calibration, and total-horizon energy. Treat deliverable reduction and offered reduction as different variables.

## 3. Asset classes and constraints

The first release contains three transparent asset models: thermostatically controlled thermal load, deadline-constrained deferrable electrical job, and charging demand with a required completion energy. The charging case is a load obligation; it must not be counted simultaneously as a storage asset controlled independently by EN-03. Include a unique asset ID and ownership of each control variable to prevent double scheduling.

Each asset exposes an intertemporal feasible set conditioned on its initial state. Constraints include minimum/maximum power, ramp limits where relevant, minimum run/rest durations where relevant, total energy/service obligation, deadline, state bounds, and opt-out/unavailable periods. A sequence that satisfies each individual interval's power bound can still be infeasible over the full horizon; validation must simulate or otherwise check the trajectory.

For thermal loads, use a simple documented model in the standalone fixture and optionally consume a validated EN-04 `ThermalEnvelope`. For charging, distinguish charger power, usable energy delivered, conversion losses, arrival/departure times, and uncertain participation. For deferrable jobs, specify interruptibility and completion rules; a noninterruptible process cannot be approximated as freely divisible demand without declaring the relaxation.

Flexibility is defined relative to an explicitly registered operating baseline, not relative to unconstrained maximum consumption. Separate physical headroom from behaviorally available participation. In synthetic scenarios, participation is a stated parameter. In measured studies, it requires evidence; never infer willingness to accept service changes from technical controllability alone.

## 4. Interfaces and consumer contract

| Artifact | Required fields and units |
|---|---|
| `FlexAsset` | Asset ID/type; model version; controllable variables; state; service/deadline constraints; availability; uncertainty; control owner |
| `FlexRequest` | UTC start/end; interval duration s; requested reduction/shift kW; notice time; recovery horizon; baseline ID; service priorities |
| `FlexEnvelope` | Horizon-indexed feasible trajectories or constraints; initial state; validity interval; power kW; energy bounds kWh; coupling constraints; uncertainty method |
| `FlexSchedule` | Per-asset power kW; activation IDs; remaining service/energy obligation; fallback and opt-out policy |
| `FlexDelivery` | Observed/simulated power kW; baseline estimate kW; delivered change kW; rebound kWh; service violations; uncertainty; availability/failure flags |

All intervals must be contiguous or explicitly identify gaps. Demand is positive consumption; generation is a separate channel. A net-meter reading must identify the contribution of uncontrolled generation before assigning a change to demand response. Envelopes expire when initial state, participation, or equipment availability changes beyond their declared validity. Consumers must revalidate, not silently use yesterday's flexibility estimate.

Proposed APIs are `estimate(asset_state, scenario, horizon)`, `compose(envelopes, uncertainty_model)`, `schedule(request, envelope)`, and `verify(schedule, counterfactual, protocol)`. The SDK must accept ordinary JSON/tabular inputs and run its synthetic example offline. FND-01 envelopes carry provenance and version compatibility; no central coordinator is needed for standalone evaluation.

## 5. Counterfactuals and data plan

In the primary simulator study, replay the same exogenous weather, occupancy, job-arrival, and failure realization through the intervention and no-intervention controllers. The control policies and resulting state trajectories may differ; that difference is part of the treatment. Freeze the no-intervention controller before observing the treatment result. Never increase the baseline's consumption to manufacture reduction.

For any measured-data extension, define a causal estimation design before making savings claims. Candidate approaches include randomized assignment where genuinely available or predeclared matched/control periods with uncertainty and confounding analysis. This specification does not assert that a suitable field intervention or counterfactual dataset exists. A regression fit to historical demand is not automatically an unbiased estimate of event-day demand.

Candidate inputs are public simulation cases, documented device models, and user-provided interval-meter records with appropriate rights. Record timestamps, meter boundaries, resolution, missingness, changes in equipment/occupancy, and data handling restrictions. Public synthetic fixtures contain no personal occupancy records. Any future measured household/workplace traces require a separate data-access and minimization plan.

The proposed main simulation spans **30 distinct event-days** across at least three load/weather regimes and a held-out asset mix, if those cases can be constructed without duplicating the same disturbance trajectory. This is a coverage floor, not statistical power. Use pilot variance to preregister sample size and effect sensitivity before releasing the held-out scenarios.

## 6. Benchmark and stress experiment design

Required controller baselines are no intervention, a transparent rule-based activation policy, and a conventional constrained scheduler. Compare pointwise envelopes with intertemporal envelopes while holding the scheduler objective and information constant. Compare independent aggregation with a correlation-aware scenario model under the same raw data. Optional decision-model scheduling uses FND-02 and is a separate arm; deterministic constraints still govern accepted schedules.

Use a proposed default **15-minute scheduling resolution** with simulator resolution fine enough to represent the relevant dynamics. Do not infer sub-minute ramp performance from 15-minute averages. Event durations and notice periods are configurable; test more than one event length so results do not depend entirely on a convenient window.

Recovery accounting begins before the event and continues until relevant service/state obligations are restored or the registered horizon ends. Use **24 hours after the event** as a proposed initial horizon and extend it when thermal/charging states have not recovered. Report unrecovered energy or delayed service explicitly at truncation. Preconditioning energy before an event belongs in the total-horizon accounting.

Stress tests include correlated opt-outs, communication loss, delayed instructions, changed departure deadlines, weather forecast bias, depleted thermal headroom, and simultaneous recovery. Include adversarial accounting fixtures such as duplicate asset IDs and a flexible device exported twice by different systems. A portfolio cannot sell or allocate the same physical response twice in its simulation ledger.

## 7. Metrics, uncertainty, and acceptance

Report event-window mean and peak reduction, total shifted/shed energy, post-event peak, total-horizon energy change, and service completion. Use clear sign conventions: positive delivered reduction means lower consumption than the baseline. Define rebound as the excess recovery-period energy relative to the same no-intervention counterfactual, and allow it to be negative. Do not divide by a near-zero baseline reduction to create unstable percentages.

Availability predictions require calibration curves and interval coverage, not only mean error. A promised confidence level is a proposed model output until verified on independent events. When uncertainty includes common weather or availability shocks, retain correlations during composition. Summing marginal confidence bounds does not generally produce the intended portfolio confidence level.

Proposed implementation gates are no undetected duplicate control ownership, no accepted schedule violating seeded deterministic service constraints, and **0.1% normalized energy-accounting residual** on analytic job/charging fixtures. Thermal-physics validation belongs to the chosen thermal model and cannot be inferred from scheduler correctness.

Analyze paired event-days with block- or event-level uncertainty. When many devices share weather and control, device counts do not equal independent experimental units. Report controller failure and opt-out denominators, worst-case recovery, and subgroup outcomes by asset class. The proposed 10% reduction target is achieved only when its preregistered uncertainty criterion and service constraints are met; otherwise publish the estimated effect and limits.

**Completion gate:** the envelope/verification SDK, complete counterfactual benchmark, conventional baselines, uncertainty/rebound analysis, and thesis. The project remains complete when flexibility is small, unreliable, or erased by rebound. Such a finding should narrow downstream offers rather than be hidden by an averaged savings score.

## 8. Reuse and implementation backlog

EN-03 `energy-orchestration` consumes envelopes and delivery traces; EN-04 supplies higher-fidelity thermal assets. AI-01 `evaluation-lab` compares controller outcomes, AI-02 checks uncertainty claims, AI-03 curates event feedback, AI-04 studies service/objective tradeoffs, and AI-05 can test whether scoped historical context improves availability prediction without leaking future events. Exchanges are optional versioned artifacts. Keep the physical feasibility core independent of provider APIs and memory services.

Proposed layout: `src/demand_flexibility/{assets,envelopes,aggregation,scheduling,counterfactuals,verification}/`, `schemas/`, `data/manifests/`, `configs/`, `tests/fixtures/`, `experiments/`, `reports/`, and `thesis/`.

| Task | Deliverable | Acceptance evidence |
|---|---|---|
| EN-05-T01 | Service, baseline, and ownership record | Demand boundary, obligations, events, recovery, and unique control IDs fixed |
| EN-05-T02 | Standalone asset models and fixtures | Power/energy/deadline semantics and constraint rejection verified |
| EN-05-T03 | Envelope and aggregation engine | Trajectory feasibility, invalidation, and duplicate ownership checks pass |
| EN-05-T04 | Counterfactual benchmark protocol | Frozen baseline, grouped splits, recovery accounting, and power plan |
| EN-05-T05 | Scheduler and uncertainty comparison | Strong baseline, correlated shocks, opt-outs, and failures retained |
| EN-05-T06 | Downstream export and thesis | Supported flexibility envelope, null results, limits, and replay reviewed |

Advance through asset validity, credible counterfactuals, calibrated envelopes, frozen experiments, and reviewed conclusions. Electricity-market participation, contractual performance guarantees, and customer load control are outside this research package. The exported envelope is evidence for further engineering, not a binding capacity promise.

## 9. Evidence register

Source intent: [Notion eng-research](https://app.notion.com/p/402a1ee8bd068049accae3dcf68095ae), accessed 2026-10-28. E-S10–E-S12 were opened on that date. No measured response, market eligibility, financial return, or completed implementation is claimed.
