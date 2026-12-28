# EN05 thermal admission: pre-freeze review correction

2026-11-17 Europe/Madrid. The16November development record is retained unchanged.
No registered full graph capture, source freeze or admission has occurred yet.

Root review found that algebraic equality of useful heat is insufficient at an
on/off branch. At Tout=−10°C, internal gains2.238kW, H=.2kW/K, C=5kWh/K and a
store4→0kWh transition, the original exponential free-temperature/gain sequence
gives Q=3.7620000000000022kW. Discharge is3.762kW. The resulting tiny positive HP
production enables pump/fan auxiliaries, so auxiliary electricity is.22kW.
The algebraic expression `H*(20−Tout)−g` gives approximately3.762kW and can
produce zero HP, switching auxiliaries to.02kW. An absolute arithmetic tolerance
cannot justify that discontinuous.20kW change.

Before freeze, EN05 was corrected to independently reproduce the original
free-equilibrium/exponential step and `−expm1/H` gain for the scalar used in all
production, sign and on/off branches. It separately verifies agreement with
the independent algebraic heat requirement within1e−8, and still checks the
exponential endpoint, analytic environmental-heat integral and store/electric
conservation. No untrusted header scalar, clipping, deadband or physical
threshold was introduced. Producer code and the source contract are unchanged.

The first corrected16-test run failed an earlier analytic test that had required
backup electricity to equal4.0 bit-for-bit: the source-sequence result was
3.9999999999999964. That assertion was changed to an arithmetic comparison;
no model equation changed for this test correction. The second run passed all
16 tests, including the exact near-zero branch regression:

```sh
PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s successors/thermal-transition-admission-v1/tests -v
```

Earlier after the16November record, a denial-sidecar fix made an absent producer
artifact ID produce an empty parent list, preserving a malformed-input denial
without a sidecar exception. Its separate regression passed before this review.
Current reviewed files in the successor are:

| File | SHA256 |
|---|---|
| `thermal_admission.py` | `d0ea1162202ad25c0fd1dcce74d99b1e1edddac36c70e75bdffc0519483972fd` |
| `study.py` | `ce88b852beca6ea5b5cf40a9299f8b8d6d80b893b350d7f2c9241cfbd12efe57` |
| `protocol.json` | `282412b4c4ceca40430cc2344d2203db61f12932f88900a280524336963c5721` |
| `source-contract.json` | `679c9238eab78a15a5fdb78516a5c9ed7b476d6a85729023325e890fdaf898bd` |
| `tests/test_admission.py` | `6e2b850b3776de52b7b449bf999910ffa62fcbd90980c96586075d1343be766e` |

Independent reconstruction of the producer's authored one-hour fixture still
passes all49attempts,38valid and11refused. The original21unit tests and1,920-row
verification already passed in development; they were not repeated after this
isolated successor correction. Original main11live source hashes,11main and
11pilot archived source hashes, the prior thermal-offer2frozen source files,
and complete-analysis1.0.1's5source/8owner-input hashes were checked unchanged.
An initial ad hoc hash check used the wrong schema keys (`source_sha256` and
`files`): it checked zero original files, then exited1 with `KeyError: 'files'`.
Those zero counts were not verification; the corrected explicit-schema checks
above passed. `git diff --check` passed.

Next action remains root review and coordinated computational freezes before
any registered graph/admission capture. No downstream effect, site feasibility,
empirical probability or physical operating authority follows from these checks.
