# Finite heat feedback at the unchanged event caps

Last updated: 2026-11-21

The new state-feedback method certifies **97 capped roles per state decoder**
at the original source event-electric limits. The old memoryless lattice-hold
policy certified none there. The 13 kW reference now has 183 certificates per
decoder, versus 89 for the old policy. These are complete conditional model
certificates, not physical demand-response delivery or energy savings.

The [frozen method](../../../../successors/lattice-feedback-v1/README.md),
[study](../../../../successors/lattice-feedback-v1/results/study.json) and
[audit](../../../../successors/lattice-feedback-v1/results/audit.json) retain
all 72 original contracts, two cap roles and four heat quanta: 576 roles. Each role
has an exact-state reference and a bounded-report variant, delta=2^-20 K.
Across both variants there are 560 certificates, 544 ideal-lattice obstructions
and 48 parent-role absences, with no resource or decoder/arithmetic unresolved
classification. The [verification receipt](lattice-feedback-verification.json)
records the numerical and preservation checks. The full portfolio goal remains
active; physical calibration and fresh installation remain open.

| Useful-heat quantum | Capped certificates | 13 kW reference certificates | Old reference certificates | Ideal-lattice obstructions across both cap roles | Parent-role absences |
| --- | --- | --- | --- | --- | --- |
| 0.001 kW | 26 | 51 | 33 | 61 | 6 |
| 0.01 kW | 25 | 48 | 29 | 65 | 6 |
| 0.1 kW | 25 | 48 | 27 | 65 | 6 |
| 1 kW | 21 | 36 | 0 | 81 | 6 |
| Total per decoder | 97 | 183 | 89 | 272 | 24 |

The table applies separately to both decoder variants; all 576 role statuses
match between them. It establishes robustness for this one authored error
bound, not general invariance to sensing error or a required sensor precision.
The 97 capped and 94 additional reference certificates concern roles where the
old policy was refuted. Old certificates remain compatible with the new ideal
outer sets. The old policy and its first outcomes remain unchanged. The new
method combines state feedback with the full outdoor-dependent observed
action ceiling; no ablation attributes the gain to one change alone.

Every alternative refers to the same hypothetical asset/control key, not a
different building, independent trial or additive capacity. No population
rate, availability probability or out-of-sample inference follows.

## What is certified

Backward finite unions preserve gaps between reachable lattice states. Current
forcing is revealed before heat in observed quarters; a common heat command
precedes the current forcing in committed quarters. Future commands may use
their own current state. Observed decisions retain actual outdoor-dependent
COP/action ceilings, and continuous forcing intersections include every
command threshold and interval interior. Checking only rectangle endpoints
would miss state-set holes.

The bounded-report policy uses a rational finite controller coefficient and
accounts for both its exponential enclosure and every report error within
delta. The selector emits an exact useful-heat grid value in the authored
model. Source comfort and both 44 h / 48 h bands remain unchanged; the 44 h state
is carried forward. Held trajectories are monotone, so node certificates also
cover continuous comfort within each ideal held quarter. No compressor
cycling, ramp or hidden within-quarter forcing is admitted.

An inward set containing the original initial state certifies an admissible
causal grid policy for every source forcing path and admitted report error.
An outward set excluding it rules out every ideal-state grid strategy under
this model and information contract. This is stronger than a refutation of
one chosen policy, and narrower than physical impossibility or a claim about
all heat resolutions. No optimal event-cap search is performed.

All 132 available exact-zero-band roles have rational path obstructions at
these four heat quanta; none has a certified exact hold. The retained rational-
command theorem requires every preceding held equilibrium to equal the target
for exact checkpoint recovery. Off-grid or inadmissible required holds provide
explicit source-path witnesses. Numerical closeness, interval overlap and
state reset do not establish exact equality. This does not exclude every
other grid resolution or symbolic real-valued control class.

## Complete evidence

The [analysis](lattice-feedback-analysis.json) and five tables retain 4,356 rows
and 76,992 cells:

- [576 source roles](lattice-feedback-roles.csv), including old-policy status.
- [1,152 decoder branches](lattice-feedback-decoders.csv), including absences.
- [2,304 checkpoint records](lattice-feedback-checkpoints.csv). Numerical
  entries describe viable state sets at that node, not realized trajectories.
  Analytical entries say which checkpoint the initial-state argument covers;
  no invented whole-state kernel is substituted for a zero-band proof.
- [132 exact-recovery arguments](lattice-feedback-exact.csv), including
  rational forcing witnesses and their full path hashes.
- [192 complete strata](lattice-feedback-strata.csv), each retaining six
  exposed profile roles without treating them as independent observations.

The complete proof tape retains 243,180 node sets. The auditor reconstructs
241,920 primary transitions and checks 241,920 finer local inclusions with a
separate 192 bit signed exponential path. It preserves the primary rational
controller midpoint when checking that controller. Direct electrical-power
binary search and endpoint-event union arithmetic provide separate numerical
paths; the maximum retained component count is 1,488. Source IO, Fraction and
the written set recursion remain shared. This is not a formal verification
of the whole program or independent physical validation.

The [Python 3.11 replay](lattice-feedback-python311.json) and
[Python 3.12 replay](lattice-feedback-python312.json) reproduce the complete
canonical tape, report and independent audit. The 54 controls per runtime include
five invented full 192 quarter footprint roles, complete continuous-event checks,
state-report error controls, exact-recovery checks and exclusive first-capture
guards. The [negative receipt](lattice-feedback-negative.json) rejects 24 actual
certificate, source, analytical-witness and unsupported-claim alterations.
The [FND receipt](lattice-feedback-fnd.json) binds eight derived artifacts,
with 24 structured payload/producer/unit and three source-graph refusals.
[Lineage](lattice-feedback-lineage.json) reopens 31 bindings over 29 distinct paths,
including the 25 transitive source files; repeated paths are not independent proof.

The [native regression](lattice-feedback-native.json) passes 21 units per runtime
and rechecks 1,920 old ledger rows plus 774,144 Decimal asset intervals. Its narrowly
checked read-only writer interception preserves the historical receipt's bytes
and modification time. Original stress failures remain, including 20 intertemporal
service failures; the unmodified writing CLI and fresh installation were not run.

The earlier large sampled `finite-thermal-policy-v1` capture remains absent and
storage-gated. These all-path synthesis proofs do not supply its sampled heat
histories, energy ledgers or paired energy contrasts. No new measurement,
calibrated heat/sensing/clock/actuator model, physical state uncertainty,
market capacity, EN03/EN04 mutation, consumer admission, hardware operation,
publication or recovered-laptop merge occurred. Supported equipment/thermal
and information metrology, then separately scoped intended-use evaluation,
remain necessary before physical transfer.
