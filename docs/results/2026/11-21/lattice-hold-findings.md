# Quantized heat and positive recovery bands

Last updated: 2026-11-21

The new clipped lattice-hold policy certifies 89 of 576 source-contract,
cap-role and useful-heat-resolution combinations over every admitted forcing
path. All 89 certificates use the 13 kW reference budget and positive recovery
bands. None delivers the source event-cap offer. This is a quantified policy
limitation, not evidence of energy savings or physical demand response.

Read the [successor](../../../../successors/lattice-hold-v1/README.md),
[protocol](../../../../successors/lattice-hold-v1/protocol.json),
[derivation](../../../../successors/lattice-hold-v1/reference.md),
[source review](../../../../successors/lattice-hold-v1/source-review.json) and
[workspace receipt](../../../../../docs/results/2026/11-21/lattice-hold-verification.json).
The [study](../../../../successors/lattice-hold-v1/results/study.json) and
[audit](../../../../successors/lattice-hold-v1/results/audit.json) preserve
all 72 contracts, six profiles, two roles and four authored heat quanta.

| Useful-heat quantum | Reference certificates | Reference refutations | Capped certificates | Capped refutations | Unavailable capped roles |
| --- | --- | --- | --- | --- | --- |
| 0.001 kW (1 W) | 33 | 39 | 0 | 66 | 6 |
| 0.01 kW | 29 | 43 | 0 | 66 | 6 |
| 0.1 kW | 27 | 45 | 0 | 66 | 6 |
| 1 kW | 0 | 72 | 0 | 66 | 6 |

Across the complete matrix there are 89 certified, 463 refuted and 24
unavailable roles, with no arithmetic-unresolved classification. Positive
bands retain 89 certified, 331 refuted and 12 unavailable roles; the other
132 refutations and 12 absences belong to exact-zero requirements.
At the finest quantum, observed-current reference roles certify five of six
profiles for each positive band; event-only and all-quarter commitment each
certify three. Coarsening loses 4, 2 and 27 certificates on the three adjacent
resolution comparisons. No converse transition occurs in this exposed grid;
no general monotonicity or independent population rate is inferred.

The policy targets 20 C by rounding the required held heat to the nearest
lattice value, ties upward, then clipping to a conservative common ceiling.
That ceiling retains the source HP-first conversion, cold-corner COP, control
and active auxiliaries, heating/backup nameplate and water-flow bound.
Clipped negative hold requirements leave their warming error; cooling is not
invented. A committed quarter chooses one published midpoint command before
its forcing is revealed. Observed quarters assume exact current forcing.
No temperature feedback, future realization or source viability kernel enters
this memoryless policy.

The residual extrema include quantizer endpoints and one-sided jump limits.
All-real independent held forcing rectangles then admit separate scalar
recurrences for lower and upper reachable extrema closures. A held trajectory
is monotone inside its quarter, so node containment certifies continuous
19.5–20.5 C comfort, together with the original 44 h and 48 h bands of
0, 0.0199, 0.02 or 0.05 K. A strict extremum beyond a service bound implies
a violating path nearby, including when the limiting disturbance is not
attained. Refutation applies to this policy; it does not contradict an old
certificate that another real-valued causal policy exists.

The 552 available queries reconstruct 105,984 quarter certificates. Full
canonical stream hashes, both checkpoint boxes and each first refutation are
retained. The separate audit rebuilds every hash with integer arithmetic and
checks 423,936 finer scalar endpoint enclosures using a different exponential
series at 192 bits. It shares the pinned data-only source reader, RC derivation
and probability-free interval theory. This is neither formal verification nor
independent physical validation. The original source forcing, caps, bands,
scientific freezes and outcomes remain unchanged.

The [analysis](lattice-hold-analysis.json) binds lossless tables of
[576 roles](lattice-hold-roles.csv), [1,104 checkpoint records](lattice-hold-checkpoints.csv),
[463 first violations](lattice-hold-witnesses.csv) and [96 strata](lattice-hold-strata.csv):
2,239 rows and 34,107 cells. Twenty-four small controls per runtime, four exact
study/audit replays, 14 complete-report corruption refusals and five derived
FND01 artifacts with 15 structured tamper refusals pass. Parent rational-recovery
controls and native 21 tests per runtime also pass. The native verifier rechecks
all 1,920 old ledger rows and 774,144 Decimal asset intervals through a narrowly
checked read-only writer interception; its historical receipt is unchanged.
The original changed-departure and other service failures remain retained.

The pending state-feedback finite-policy capture remains absent: no capture
claim, result or failure file was created there. These small all-path certificates
are not its missing sampled execution, energy ledgers or paired energy contrast.
Storage Guard reports 9.4 GiB free against 34 required; no install, environment,
large capture or fresh source export was attempted. No EN03/EN04 write, physical
control, publication, branch, commit, PR or recovered-laptop merge occurred.

The next scientific question is whether a source-compatible causal feedback
policy can deliver the event cap with finite heat quanta and the same positive
bands. That needs its own bounded implementation proof and intact storage
gate, followed by independently supported sensing, actuator and thermal data.
This study establishes no savings, optimal cap, calibrated precision, hardware
performance or operating authority. The portfolio goal remains active.
