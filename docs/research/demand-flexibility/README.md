# Demand flexibility under service limits

## Questions and order

1. Which service constraints bind for each load?
2. How much demand can move without shifting a violation to the recovery period?

## Hypotheses

Working interpretation of the [study scope](../../../docs/provenance/EN-05-demand-flexibility.md). Apparent flexibility may shrink once deferred service is restored.

## Reasoning

A reduced load during one interval can require extra consumption later.

## Method

Compare each synthetic schedule with its matched baseline through the recovery period and count service violations. Use the [recorded method or acceptance criteria](../../../docs/references/acceptance.md). This outline leaves the original protocols and thresholds unchanged.

## Evidence and status

See the [study record](../../../README.md) and [supporting references](../../../REFERENCES.md) for existing results. Synthetic counterfactuals do not establish achievable savings at a real site. The next review should check the first question against the recorded assumptions before extending the comparison.

## Reproducibility

[Source layout v2](../../../successors/source-layout-v2/README.md) tests whether the publication can be recovered from this checkout. See the [replay procedure](../../runbooks/frozen-replay.md) before running historical commands.
