# Joint sensor errors and thermal flexibility

The two-report model measures outdoor temperature and internal
gain before choosing a heat command in originally committed
quarters. Each error budget is expressed as a fraction of that
sensor's source halfwidth. The full heat-equivalent widths of
the two forcing components match throughout the registered
profiles. Consequently the sum of the error fractions fixes
the width of the possible hold heat. How the error splits
between sensors can still affect the electrical action ceiling.
[Model and proof](../../../../successors/joint-forcing-v1/README.md) ·
[Earlier single-report evidence](forcing-threshold-findings.md)

At a fixed sum of error fractions, the tighter outdoor report
gives the more permissive control problem. The cold edge of its
posterior determines the maximum feasible heat under the
electrical cap. The best and worst allocations bracket every
other allocation with that sum. For sums from one to two, they
recover the single-report experiments at the corresponding
error fraction of sum minus one. This transfers the earlier
certified and excluded endpoints to the joint-error plane.

All 576 registered roles keep their original caps, heat quanta,
forcing paths and recovery bands. The study transfers exact
recovery results, same-information roles and admissible
single-report certificates. Full-information exclusions at
the same or a larger cap further reduce the cases requiring a
new joint numerical calculation. No source role is dropped.

## Transferred threshold brackets

Fifty brackets cover all 25 earlier threshold roles under both
state decoders. The table follows the equal-error diagonal and
gives the least and most tolerant case in each group. Values
are percentages of each channel's respective halfwidth. The
upper endpoint also uses the transferred lattice ceiling where
it is tighter than the numerical refusal.

| Electrical cap | State decoder error (K) | Cases | Least tolerant | Most tolerant |
| --- | ---: | ---: | ---: | ---: |
| Original | 0 | 10 | 88.0005–88.0066% | 99.2737–99.2798% |
| Original | 2⁻²⁰ | 10 | 87.9944–88.0066% | 99.2432–99.2554% |
| 13 kW comparison | 0 | 15 | 87.4939–87.4983% | 99.8718–99.8733% |
| 13 kW comparison | 2⁻²⁰ | 15 | 87.4878–87.4983% | 99.8657–99.8733% |

The common certified equal-error fraction with the bounded
state decoder is exactly 7167/8192. For these profiles this
gives approximately ±0.87488 K outdoors and ±0.17498 kW in
internal gain simultaneously. Above the shared upper limit,
at least one of the 25 roles is excluded. The exact continuous
threshold inside the bracket remains open.

## New cases requiring both reports

Six earlier single-report exclusions had no matching
full-information refusal at an equal or larger electrical cap.
Both exact reports certify four of the six. The four cover
the mild and cold forcing boxes at the original caps, with
0.1 kW heat commands and ±0.02 or ±0.05 K recovery bands.
With the bounded state decoder, their common bracket on the
sum of the two error fractions is 1332/4096 to 1336/4096.
The two extreme allocations and the equal-error allocation
produce the same bracket, so it applies to every allocation.

If both sensors have the same normalized error, this means
16.2598–16.3086% of each halfwidth. The certified endpoint
corresponds to approximately ±0.16260 K outdoors and
±0.03252 kW internally. Under exact indoor-state feedback,
the equal-error bracket narrows to 16.2964–16.3086%.
An error of 25% of each halfwidth already excludes all six
new cases, including both extreme allocations at the same sum.
The two cases with 1 kW commands are excluded even with both
forcing signals exact.

On the equal-error path, the four 0.1 kW cases have their last
empty backward set at node 71 at the first refused sum. The event
starts at node 72.
The two 1 kW cases have an empty set at event start, node 72,
with exact reports. In the full matrix, exact dual reports
certify 309 roles per state decoder, compared with 305 for
either exact single report. There are 243 excluded and 24
unavailable roles per decoder at the exact dual endpoint.

The independent implementation reproduces all 402 joint
queries and their 1,206 full node-series digests. Both
scientific artifacts replay byte for byte on Python 3.11
and 3.12.

The first development check compared the lattice result's source
identifier with the protocol file hash. The field binds the
freeze hash. The pre-freeze correction checks that hash and the
analytic implementation's own freeze. The original development
receipt remains linked.
[Development check](joint-forcing-development.json) ·
[Corrected check](joint-forcing-development-retry.json)

This is a synthetic thermal model with bounded report errors.
Field calibration and operating qualification remain open.

[Exact study](../../../../successors/joint-forcing-v1/results/study.json) ·
[Independent audit](../../../../successors/joint-forcing-v1/results/audit.json) ·
[Verification](joint-forcing-verification.json)
