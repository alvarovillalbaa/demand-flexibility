# EN-05 published source replay v2

## Question

Can a reader recover the published inputs for **demand flexibility under service limits** from the new layout without fetching an older checkout?

## Hypothesis and method

Every entry in the [baseline](https://github.com/alvarovillalbaa/demand-flexibility/tree/fa9805bf95cafe107533d71bb15cee450bd970af) should be reproducible at its original path. A single missing or changed byte rejects the export. This is a separate study of reproducibility. The original methods, thresholds and numerical results keep their own versions.

1. The [protocol](freeze.json) pins the baseline commit and tree, verifier and [SHA-256 inventory](inputs.sha256). The inventory comes from the published revision before relocation.
2. The [input map](bindings.json) translates historical names into checkout paths. Unlisted names stay unchanged. Where a live document changed, a byte-for-byte fixture preserves the old version.
3. [The runner](study.py) checks every byte sequence and the presence of the registered digests in their original records. It stages only listed entries. [Negative controls](test_controls.py) exercise missing or changed data, altered bindings, link substitution, unsafe paths and existing destinations.

## Evidence

The [recorded result](results/study.json) covers 821 published entries, including 0 symbolic links. The map accounts for 17 changed locations, including 6 inputs moved in this revision. All 30 digest references across 5 records matched for 7 bound inputs. Independent comparison of the staged output to the original Git blobs found no differences.

## Replay

From the repository root, run the following checks with Python 3.11 or later.

~~~sh
python3 -B successors/source-layout-v2/study.py replay
python3 -B successors/source-layout-v2/test_controls.py
~~~

Use the [export procedure](../../docs/runbooks/frozen-replay.md) for historical commands. The [evidence limits](../../GAPS.md) still apply. The test cannot recover unpublished inputs or establish a new scientific result. Changes to frozen inputs or the protocol require a new version.
