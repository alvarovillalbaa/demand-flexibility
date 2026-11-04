# EN-05 requirement evidence

Last updated: 2026-11-04

Scope is one spec's development delivery. Independent human research review is
deferred by the user's explicit instruction; the checks below are local proof.

| Requirement | Authoritative implementation/evidence |
|---|---|
| T01: demand boundary, baseline, service, ownership | model.md; reference-v1 in assets.py; frozen main protocol; duplicate IDs and cross-system physical-control rejection tests |
| T02: three asset models and units | assets.py and verification.py; thermal buffer, jobs with explicit interruptibility, charging with conversion losses/arrival/departure; analytic energy and job interruption tests |
| T03: temporal envelopes, uncertainty, invalidation | envelopes.py, aggregation.py, scheduling.py; six schemas and examples; stale state/version/availability/units/expiry rejection; joint samples versus independent marginals from identical calibration data |
| T04: credible counterfactual, split, recovery, sample size | pilot and main protocols/freezes; original pilot archive and analysis; 60 distinct main days, 3 regimes, 36 held-out mix days; 24 h recovery plus pre-event accounting; paired baseline/exogenous hash audit |
| T05: conventional scheduler and stress study | exact per-asset DP checked against exhaustive enumeration; coordinate-descent portfolio heuristic with explicit optimality limits; 1920 original rows across 4 arms and 8 stresses; every planned trajectory gated; opt-outs, withdrawals and failures retained |
| T06: downstream files and thesis | examples/portfolio.json, schedule.json, delivery.json; FND-01 artifacts/dataset/experiment/results and linked bundle; file-only consumer; reports/thesis.md, main/comparison.csv and main/peak-reduction.svg |
| H1: paired peak reduction with service | reports/main/analysis.json H1; all 60 nominal intervention and baseline deliveries service-complete; event-day bootstrap; synthetic applicability only |
| H2: equal information/objective | scheduling.py changes only temporal constraints between pointwise and intertemporal; comparison is explicitly proposal-level, with every accepted arm independently gated |
| H3: correlation and calibration | same 80 calibration rows; Brier, fixed reliability bins, nominal 90% interval coverage, and stress coverage; null interval crossing zero retained |
| Accounting gate ≤0.1% normalized residual | scripts/verify.py independently checks 774144 asset intervals using Decimal, sign/energy/rebound identities and aggregate meters; analytic charging conversion test |
| Time/ownership adversarial fixtures | duplicate physical variable under different owner; version, time gaps, UTC, simulator resolution, baseline inflation, changed realization, impossible fallback and tampered powers all reject |
| Reproduction and review limits | docs/results/2026/11-04/source-export.json: gitless, networking disabled, full main and archived-pilot exact replay, 4 CLI payload matches; 21 unit tests; no fresh installation/hosted CI/human scientific review claim |

Optional FND-02/provider arms and EN-03/04 runtime integrations are not selected
study arms. The file-only consumer proves the exported envelope's schema,
digest, validity and unique ownership; it does not claim downstream dispatch
or physical operation. Scientific extension requires permitted measured data,
validated equipment dynamics and separately frozen external validation.
