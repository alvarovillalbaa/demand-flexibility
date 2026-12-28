# Exact recovery with rational held commands

The [frozen derivation](../../../../successors/rational-recovery-v1/reference.md)
proves a conditional result: in the constant-coefficient RC model, finite
rational held heat and positive rational hold durations can return exactly to
the rational initial temperature only by holding it throughout. Adaptive heat
selection and unequal rational hold times do not change that pathwise result.
The proof uses the distinct-algebraic-argument linear-independence form of
[Lindemann-Weierstrass](https://isa-afp.org/entries/Hermite_Lindemann.html),
also stated in the [Popescu abstract](https://arxiv.org/abs/2306.14352v2).
Those abstracts were inspected; no local Isabelle build or formal verification
of this application was performed. This extends the already exposed equal-quarter
lemma, rather than presenting the old lemma as an independent discovery.

The [first study](../../../../successors/rational-recovery-v1/results/study.json)
and [independent audit](../../../../successors/rational-recovery-v1/results/audit.json)
retain all 72 source contracts, six forcing profiles, 1,152 quarter records and
144 role records. Exact-zero service occurs in 18 contracts/36 roles: 11 admit
an exact hold, 22 are impossible in the specified rational-command class and
three retain unavailable parent caps. Of the 108 positive-band roles, 105 remain
not applicable and three retain unavailable caps. Missing caps take precedence;
no positive-band feasibility conclusion follows.

| Status | Roles |
| --- | ---: |
| EXACT_HOLD_ADMITTED | 11 |
| IMPOSSIBLE_RATIONAL_EXACT_RECOVERY | 22 |
| NOT_APPLICABLE_POSITIVE_BAND | 105 |
| PARENT_ROLE_UNAVAILABLE | 6 |

The 66 feasible real-control source contracts and six certified source negatives
retain their original statuses, caps, bands and hashes. Different representation
classes explain the new result; the source certificates are not replaced.
All contracts refer to the same hypothetical asset/control, so these counts
cannot be added as physical capacity.

## Complete exact-zero matrix

Here A means EXACT_HOLD_ADMITTED, I means IMPOSSIBLE_RATIONAL_EXACT_RECOVERY,
and U means PARENT_ROLE_UNAVAILABLE. The capped role uses its stored source
event cap during quarters 72..79 and 13 kW otherwise. Baseline uses 13 kW
throughout. The full [roles table](rational-recovery-roles.csv) retains each
failed quarter, exact power excess and first obstruction; [source contracts](rational-recovery-contracts.csv)
retain every original wrapper hash.

| Profile | Information mode | Capped | Baseline 13 kW |
| --- | --- | --- | --- |
| heating-mild-nominal | observe_current | I | A |
| heating-mild-nominal | commit_event_heat | I | A |
| heating-mild-nominal | commit_all_heat | I | A |
| heating-mild-box | observe_current | I | A |
| heating-mild-box | commit_event_heat | I | I |
| heating-mild-box | commit_all_heat | U | I |
| heating-cold-nominal | observe_current | I | A |
| heating-cold-nominal | commit_event_heat | I | A |
| heating-cold-nominal | commit_all_heat | I | A |
| heating-cold-box | observe_current | I | A |
| heating-cold-box | commit_event_heat | I | I |
| heating-cold-box | commit_all_heat | U | I |
| heating-warm-nominal | observe_current | I | A |
| heating-warm-nominal | commit_event_heat | I | A |
| heating-warm-nominal | commit_all_heat | I | A |
| heating-warm-box | observe_current | I | I |
| heating-warm-box | commit_event_heat | I | I |
| heating-warm-box | commit_all_heat | U | I |

All 15 available exact-zero capped roles fail. In the mild-box event's first
quarter, the two rational corners require useful heats 13/5 and 9/5 kW. A heat
chosen before knowing the current corner cannot hold both; later rational
recourse cannot restore exact terminal equality. Observing the current forcing
removes that information obstruction but does not remove the stored cap.
For example, mild-nominal quarter 72 needs 5819/6450 kW electric power while
its capped role allows 1/50 kW: exact excess 569/645 kW.

The warm-box profile needs negative hold heat in 64 quarters: 40..71 and
136..167, reaching -2/5 kW at the warm/high corner. Heating-only equipment
cannot implement that hold, even under the 13 kW baseline. The first failure
is quarter 40, with required heat interval [-1/10, 7/10] kW. Negative heat is
retained as an obstruction, never clipped to zero.

## Event power thresholds and numerical contrast

These outward decimal brackets enclose exact rational maximum hold powers in
quarters 72..79; all six maxima occur at indices 76..79. They apply after
information and heating feasibility checks. In particular, warm-box's event
threshold does not repair its earlier heating-only failure. Full exact values
and every quarter appear in the [analysis](rational-recovery-analysis.json) and
[quarter table](rational-recovery-quarters.csv).

| Profile | Event hold threshold kW, outward | All 192 quarters within heat range |
| --- | --- | --- |
| heating-mild-nominal | [0.955289690979, 0.955289690980] | True |
| heating-mild-box | [1.094438825696, 1.094438825697] | True |
| heating-cold-nominal | [1.835840389784, 1.835840389785] | True |
| heating-cold-box | [2.018039819449, 2.018039819450] | True |
| heating-warm-nominal | [0.489066616428, 0.489066616429] | True |
| heating-warm-box | [0.607405932821, 0.607405932822] | False |

For two quarter holds with equilibrium offsets [1,-a0] K, replacing the true
decay by rational a0 produces exact surrogate cancellation. With the true
a=exp(-1/100), the endpoint error is (1-a)(a-a0). Independent positive-exp
reciprocal and alternating negative-exp series give these outward enclosures:

| Rational surrogate decay | True endpoint error K, outward |
| --- | --- |
| 99/100 | [0.000000495854, 0.000000495855] |
| 999/1000 | [-0.000089055643, -0.000089055642] |

The theorem gives no universal positive error floor or practical accuracy
threshold. Arbitrarily small nonzero excursions remain possible. A symbolic
real command with final offset -exp(-1/100) can cancel the first offset; it is
outside the rational class and has no implemented hardware decoder here.

## Verification and limits

Twenty authored controls pass on Python 3.11 and 3.12. Twelve exponential
normal forms retain three exact-hold identities and nine nonidentities;
the [coefficient table](rational-recovery-normal-forms.csv) includes nonuniform
durations and a tiny nonzero excursion. The independent audit reconstructs
4,608 rectangle-corner heat checks, 6,336 role-quarter power budgets, all 12
normal forms by a separate recurrence and both surrogate bounds. It imports
neither primary model nor study, while sharing source IO, the card and theorem.
Four phase replays reproduce exact first bytes. Twelve complete-report
corruptions are refused; five FND artifacts refuse 15 structured payload,
producer and unit changes. The [owner verification](rational-recovery-verification.json)
records full tables, runtime readbacks and preservation.

The original 21 native tests pass on each runtime. The native verifier's full
assertions recheck 1,920 rows and 774,144 Decimal asset intervals through a
read-only writer interception; its historical receipt hash, bytes and mtime
remain unchanged. Its retained service failures by arm remain intertemporal20,
no_intervention12, pointwise12 and rule12. This is source-runtime verification,
not an unmodified writing CLI, source export or fresh installation.

Two operational failures are retained in root evidence: the first prefreeze
receipt lacked its new date directory, and the first FND invocation used a
runtime without jsonschema. The directory was created and the existing 3.12
environment used; no installation, frozen scientific change or outcome rewrite
was required.

The controller-class claim covers rational realizations of the published
rectangles, arbitrary finite rational commands and rational hold durations.
It is not an all-real forcing, time-varying-loss, nonheld-control or physical
equipment theorem. Synthetic source forcing is not empirical validation.
No positive-band delivery, new energy/saving, realistic sensor/cycling model,
whole-site EN03 admission, physical calibration or operating authority follows.
The original discrete energy-buffer SDK remains a different model.

The [576-slot prepared policy](../../../../successors/finite-thermal-policy-v1/README.md)
is still unexecuted under its storage gate: no capture claim, study or failure
file was created. This bounded structural study is not its missing delivery or
paired-energy evidence. Source export/fresh installation also remain storage-gated.
The next useful study is a separately registered positive recovery tolerance
or a declared symbolic-real actuator representation with implementation error
bounds, followed by supported physical forcing/state/actuator observations.
Recovered laptop data remain unmerged pending provenance reconciliation.
