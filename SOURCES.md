# Study sources

## Study inputs

The [original specification](docs/provenance/EN-05-demand-flexibility.md) records the proposed scope. Use the [current research unit](docs/research/demand-flexibility/README.md) to distinguish proposed questions from measured outcomes.

- [01-research-method.md](docs/provenance/01-research-method.md)
- [02-interface-contracts.md](docs/provenance/02-interface-contracts.md)
- [03-execution-plan.md](docs/provenance/03-execution-plan.md)
- [archive-provenance.json](docs/provenance/archive-provenance.json)
- [Original source notes](docs/provenance/source-notes.md)

## Publication evidence

The [publication review](docs/results/2026/12-14/publication.json) records the source comparison and its limits. The [portable records](docs/results/2026/12-14/portable/README.md) are derivatives for review. Keep the original inputs for replay. See the [additional provenance review](docs/results/2026/12-14/additional-review.md).

## Portable verification records

These entries locate review copies in the published JSON. Match the source field to the original path below. The digest identifies the original file, before machine-specific paths were replaced.

### lattice-feedback-verification

- Source `docs/results/2026/11-21/lattice-feedback-verification.json`
- [Portable record](docs/results/2026/12-14/portable/11-21.json)
- Original SHA-256 `1837776d471ede2419247c0ef0ea76fa4712d8b828687a8439b7c0f79f4526dd`

### noisy-forcing-verification

- Source `docs/results/2026/11-24/noisy-forcing-verification.json`
- [Portable record](docs/results/2026/12-14/portable/11-24.json)
- Original SHA-256 `44840b779935269f6ce0eefeeb0784850fcf124468f921109c8c454bf1d32b0b`

### partial-forcing-verification

- Source `docs/results/2026/11-24/partial-forcing-verification.json`
- [Portable record](docs/results/2026/12-14/portable/11-24.json)
- Original SHA-256 `d6dff061ba6be7ff60b37090b48242b6bc660a18111a24e62555ff98abae0919`

## Frozen evidence

The [replay guide](docs/runbooks/frozen-replay.md) maps the original inputs to their current locations. Historical paths and hashes in receipts refer to the [published snapshot](https://github.com/alvarovillalbaa/demand-flexibility/tree/fa9805bf95cafe107533d71bb15cee450bd970af).

The [v2 input map](successors/source-layout-v2/bindings.json) binds the current files to the published names. The [frozen inventory](successors/source-layout-v2/inputs.sha256) lists the expected bytes for each entry.
