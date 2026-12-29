# Replay frozen studies

Use the [current source register](../../SOURCES.md) for new work. A frozen verifier may also check old documentation paths, instructions or report hashes. The [pre-migration revision](https://github.com/alvarovillalbaa/demand-flexibility/tree/fa9805bf95cafe107533d71bb15cee450bd970af) preserves those names and bytes together. The original source references in JSON are relative to that revision.

## Current checkout

Keep the 7 files below byte-identical at their registered paths. For example, [this study record](../../successors/lattice-feedback-v1/source-binding.json) pins [docs/sources/archive-provenance.json](../../docs/sources/archive-provenance.json). Only [SOURCES.md](../../SOURCES.md) tracks new sources. Treat the paths below as study inputs. A change to a bound file requires a separately versioned study.

- [AGENTS.md](../../AGENTS.md)
- [docs/sources/01-research-method.md](../../docs/sources/01-research-method.md)
- [docs/sources/02-interface-contracts.md](../../docs/sources/02-interface-contracts.md)
- [docs/sources/03-execution-plan.md](../../docs/sources/03-execution-plan.md)
- [docs/sources/EN-05-demand-flexibility.md](../../docs/sources/EN-05-demand-flexibility.md)
- [docs/sources/archive-provenance.json](../../docs/sources/archive-provenance.json)
- [docs/sources/references.md](../../docs/sources/references.md)

The archive is useful for comparisons with the original publication. It cannot supply any owner files that were omitted from publication.

## Export the historical layout

From a clone containing the revision below, run this in a shell with pipeline error checking. Use a fresh directory with room for the export. For a shallow clone, fetch the revision first or use the [matching source archive](https://github.com/alvarovillalbaa/demand-flexibility/archive/fa9805bf95cafe107533d71bb15cee450bd970af.tar.gz).

~~~sh
set -eo pipefail
revision=fa9805bf95cafe107533d71bb15cee450bd970af
test "$(git rev-parse "$revision^{tree}")" = "3b1de448c0fdb32e0a6827e38a04e71e5fe705ea"
stage=$(mktemp -d)
git archive --format=tar --prefix=demand-flexibility/ "$revision" | tar -xf - -C "$stage"
cd "$stage/demand-flexibility"
~~~

Use the [commands at that revision](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/README.md) inside the export. For commands requiring Git history, use a separate clone at the same revision. Supply only authorized sibling inputs at the revisions specified by the study. A published derivative cannot replace a required original. Stop on any missing input or digest mismatch. Keep new output separate from the archived receipts.

## Input locations

Each row identifies the original path, the current file and its SHA-256. The full Git archive was checked against all 821 tracked entries in the revision. The check covers the published tree only.

| Original | Current | SHA-256 |
| --- | --- | --- |
| [docs/sources/01-research-method.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/01-research-method.md) | [docs/sources/01-research-method.md](../../docs/sources/01-research-method.md) | 4b81599ed7548e9200e8efd3319737c00a8a6ad8f9478b28cfb0787c1cd59d8e |
| [docs/sources/02-interface-contracts.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/02-interface-contracts.md) | [docs/sources/02-interface-contracts.md](../../docs/sources/02-interface-contracts.md) | 0f63455ea2dc622dcb3ea37f90b3dc419acb79120f09c9a920577dc908d68499 |
| [docs/sources/03-execution-plan.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/03-execution-plan.md) | [docs/sources/03-execution-plan.md](../../docs/sources/03-execution-plan.md) | 53847ec5dfab0ce285f18b45ec6d4ddf0dfa150ff4a448a9abf910d7a1d08945 |
| [docs/sources/EN-05-demand-flexibility.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/EN-05-demand-flexibility.md) | [docs/sources/EN-05-demand-flexibility.md](../../docs/sources/EN-05-demand-flexibility.md) | 6ac085e8cab2c5e7780272cc09b6d680f0d3f1f72cf084747e01129fd492ecb5 |
| [docs/sources/archive-provenance.json](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/archive-provenance.json) | [docs/sources/archive-provenance.json](../../docs/sources/archive-provenance.json) | 9c9546b234d9b1d4ff3c9452092eca5b6ca9d89613777b6ee8aff6af1ccfbd63 |
| [docs/sources/references.md](https://github.com/alvarovillalbaa/demand-flexibility/blob/fa9805bf95cafe107533d71bb15cee450bd970af/docs/sources/references.md) | [docs/sources/references.md](../../docs/sources/references.md) | 35b8dfb68f9e5a30daf0997fccbbfdbb22ef27b258161f846b396315a26b33e1 |
