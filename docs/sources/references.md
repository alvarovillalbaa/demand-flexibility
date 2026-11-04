# Source register

Last updated: 2026-11-04

The authoritative intent is the supplied EN-05 spec and common method captured
byte-for-byte from `eng-research-specs-2026-10-28.zip`. The
[archive receipt](archive-provenance.json) records its SHA-256 and member hashes.
The source ZIP proposed these studies; it did not contain measured results.

Primary sources opened on 2026-11-04:

- [DOE/FEMP, Federal Demand Flexibility](https://www.energy.gov/cmei/femp/federal-demand-flexibility):
  distinguishes load reduction and load shifting. It supports reporting their
  separate energy outcomes. No US program eligibility, tariff, revenue or
  willingness to participate is inferred for these invented assets.
- [BOPTEST core KPIs](https://ibpsa.github.io/project1-boptest/docs-design/core_kpi.html):
  separates thermal discomfort, energy use and 15-minute peak demand. This
  motivates the separate service, energy and peak metrics; BOPTEST was not run
  and does not validate the bespoke buffer model.
- [BOPTEST API](https://ibpsa.github.io/project1-boptest/docs-userguide/api.html):
  documents initialization, measurements and time stepping for simulation.
  This is a reference for an optional future model comparison, not an imported
  simulator or a completed integration.

FND-01 schemas and validator were read locally from `research-contracts` and
used without vendoring or modifying that repository. EN-04's AGENTS, README,
release receipts and export examples established the adjacent artifact
boundary. Its optional `ThermalEnvelope` integration remains outside this
standalone release; no EN-04 thermal fidelity is claimed.

Every bundled event-day, load parameter, control, forecast and participation
sample is an original synthetic T2 fixture. There are no third-party meter
records, measured occupancy traces, personal data or redistributed equipment
maps. [Dataset rights and splits](../../results/contracts/dataset.json) restrict
the declaration to private research and offline verification; no general
redistribution license is inferred.
