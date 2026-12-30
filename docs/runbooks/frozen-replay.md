# Replay frozen studies

## Current checkout

From the repository root, use Python 3.11 or later with the standard library. The [v2 study](../../successors/source-layout-v2/README.md) checks the full published inventory. The stage command verifies it again while writing a new directory. No Git history, credentials or network access are needed for this step.

~~~sh
python3 -B successors/source-layout-v2/study.py replay
python3 -B successors/source-layout-v2/test_controls.py
work=$(mktemp -d)
python3 -B successors/source-layout-v2/study.py stage "$work/demand-flexibility" && cd "$work/demand-flexibility"
~~~

Use the [original commands](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/README.md) inside the export. Stop on any error. Keep outputs separate from archived results. A frozen command that reads Git history needs a separate clone at [the original revision](https://github.com/alvarovillalbaa/demand-flexibility/tree/fa9805bf95cafe107533d71bb15cee450bd970af) with tree `3b1de448c0fdb32e0a6827e38a04e71e5fe705ea`. Supply any authorized sibling repositories or original owner records at their specified revisions. A public projection cannot replace an original.

## Bound inputs

The [complete mapping](../../successors/source-layout-v2/bindings.json) also covers earlier publication moves and exact snapshots of edited files. Each row below opens the original and the corresponding input in this revision. Update the [live source register](../../SOURCES.md) separately.

| Published name | Current input |
| --- | --- |
| [AGENTS.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/AGENTS.md) | [successors/source-layout-v2/originals/AGENTS.md.snapshot](../../successors/source-layout-v2/originals/AGENTS.md.snapshot) |
| [docs/sources/01-research-method.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/01-research-method.md) | [docs/provenance/01-research-method.md](../../docs/provenance/01-research-method.md) |
| [docs/sources/02-interface-contracts.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/02-interface-contracts.md) | [docs/provenance/02-interface-contracts.md](../../docs/provenance/02-interface-contracts.md) |
| [docs/sources/03-execution-plan.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/03-execution-plan.md) | [docs/provenance/03-execution-plan.md](../../docs/provenance/03-execution-plan.md) |
| [docs/sources/EN-05-demand-flexibility.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/EN-05-demand-flexibility.md) | [docs/provenance/EN-05-demand-flexibility.md](../../docs/provenance/EN-05-demand-flexibility.md) |
| [docs/sources/archive-provenance.json](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/archive-provenance.json) | [docs/provenance/archive-provenance.json](../../docs/provenance/archive-provenance.json) |
| [docs/sources/references.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/references.md) | [docs/provenance/source-notes.md](../../docs/provenance/source-notes.md) |
