# Complete-matrix and paired-service analysis

Added 2026-11-16. Active successor: `en05-complete-analysis/1.0.1`.
This corrects H1 inference gates in the retained synthetic flexibility study.
It changes no asset dynamics, schedule, service obligation, original case,
ledger, source file, protocol or frozen outcome.

## Reproduced failures

The original `scripts/analyze.py` derives its primary denominator from rows
present in the ledger, silently overwrites duplicate keys for peer lookups,
and checks intervention service without requiring baseline service.
Using the unchanged original analyzer in owned temporary directories:

| Mutation to the retained ledger | Original primary result |
|---|---|
| Remove one nominal intertemporal day | 59 days; `target_met: true` |
| Duplicate one nominal intertemporal day | 61 days; `target_met: true` |
| Mark one nominal baseline-service flag false | `all_service_obligations_met: true`; `target_met: true` |

The [retained original counterexamples](../../successors/complete-analysis-v1/results/legacy-counterexamples.json)
include the original false-positive results and source bindings. Only temporary
ledger copies and temporary reports were written during these reproductions.
These are diagnostic mutations of the same existing observations; they do not
add independent event-days.

The [original main protocol](../../experiments/main-protocol.json) requires
exactly 60 registered event-days crossed with eight stresses and four arms,
all 1,920 scheduled rows retained, and both baseline and intervention service
for primary acceptance. It forbids primary estimation when any scheduled row
is missing or erroneous. The counterexamples violated those declared rules.
The intact original ledger satisfies them; these diagnostics do not imply a
changed scientific conclusion for that intact ledger.

## Corrected gate

`analyze_primary(rows, cases, protocol)` starts from the registered cases and
their one-to-one scenario/group mapping. Every intended case × stress × arm
slot must appear exactly once with one attempt. Missing, duplicate, unexpected,
erroneous, nonfinite or mismapped rows deny the primary estimate. The report
retains issue counts/examples and the fixed expected denominator; it reports
no successful-case mean or interval for incomplete input.

Nested delivery scenario/stress/controller/temporal labels must match the
registered outer slot and the original arm definition. Peers within every
case/stress must share the realized-input hash, baseline hash, complete baseline
power trace and baseline-service assertion. No-intervention observed power
must equal its reference power, and its service flags cannot contradict one
another. These checks apply to **all registered stresses**, not only nominal.

For otherwise valid complete input, the nominal effect is recomputed from the
full recorded power arrays and the case's event window. Its stored fraction
must agree. H1 acceptance requires the nominal intervention service, its
baseline service and both service flags on the matched no-intervention row.
A consistent service failure retains the effect with `target_met: false`.
Contradictory assertions deny inference instead of choosing a favorable flag.

The denominator floor remains the original **0.01 kW**. A day at or below that
registered support blocks the primary estimate; it is not removed from the
sample. The 0.10 target and original bootstrap remain unchanged: 2,000 whole
event-day draws, seed 61800, sorted indices 49/1949. The 1e-12 stored-fraction
tolerance and 1e-9 kW reference-power equality tolerance serve arithmetic
consistency only. They are not new effect thresholds, physical error limits
or empirical operating guarantees.

## Source lineage and reviewed correction

The successor lives outside the original source discovery paths. The original
11 measured code paths still match `experiments/main-freeze.json` exactly.
The source loader also checks the original protocol, case and ledger byte
hashes. Reports carry both canonical finite-JSON input fingerprints and original
file-byte bindings; these have different serialization boundaries. Invalid
nonfinite/unserializable input has an explicit null canonical digest and denied
inference, rather than an apparently valid input hash.

The first successor was frozen locally as an exploratory correction after
original outcomes had already been observed. Independent review caught missing
peer baseline-service and nested stress checks before that freeze. After its
first results, a further review found that no-intervention consistency was
checked only for nominal stress. The
[retained review-gap reproduction](../../successors/complete-analysis-v1/results/review-gap.json)
shows the first version accepting a contradictory non-nominal reference flag.

Before the 1.0.1 placement correction, all ten first-version source/freeze/result
and initial-receipt files were archived and compared byte for byte. The
[12,774-byte history archive manifest](../../successors/complete-analysis-v1/history/1.0.0/manifest.json)
binds those members. Ordinary first-version outcomes, protocol, freeze and
initial receipt remain unchanged. The
[1.0.1 correction protocol](../../successors/complete-analysis-v1/protocol-v1.0.1.json)
and [new exploratory freeze](../../successors/complete-analysis-v1/freeze-v1.0.1.json)
bind the all-stress placement correction and unchanged original inputs. Neither
local freeze is external preregistration or an untouched confirmatory study.

## Evidence and limits

On the intact ledger, all 1,920 slots and 60 event-day mappings are valid. The
[active result](../../successors/complete-analysis-v1/results/v1.0.1/intact-analysis.json)
matches the original H1 mean exactly: 0.5114819575582334, with interval
[0.46496832718009395, 0.5512692778241247], and retains `target_met: true` under
the declared invented simulator distribution. All 60 nominal baseline and
intervention service flags pass.

Thirteen focused tests cover analytic complete matrices, missing/duplicate/error
rows, nonfinite values, intended-unit mapping, paired-service failure versus
contradiction, nested slot identity, unpaired counterfactuals, normalization,
unchanged denominator support and reference consistency across every stress.
The [seven retained mutations](../../successors/complete-analysis-v1/results/v1.0.1/corrected-mutations.json)
deny primary success, including non-nominal reference power/service corruption.
The original 21 tests passed. The original independent verifier also passed all
1,920 rows and 774,144 Decimal asset intervals, with maximum normalized residual
2.32e-14. Its original receipt was compared for equality without rewriting it.

The [verification receipt](../results/2026/11-16/complete-analysis-v1.0.1-verification.json)
records checks and preservation boundaries. Reproduction commands are in the
[successor README](../../successors/complete-analysis-v1/README.md).
Original H2/H3 outputs remain historical; this successor does not reanalyze them.

Uniquely mapped labels, consistent hashes/traces and service flags do not prove
empirical independence, an unbiased measured counterfactual or equipment
physics. This release adds no physical simulations, measured observations,
market qualification or control authority. The next scientific step is a
separately preregistered whole-event study using independently supported asset
models and counterfactual evidence; the existing synthetic rows are not a fresh
holdout for that future work.
