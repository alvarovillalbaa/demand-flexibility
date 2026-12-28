# EN05 thermal transition admission: development verification

2026-11-16. This records pre-freeze development and source/equation review,
not a registered graph capture, preregistration, empirical observation or site
dispatch experiment. The work is isolated in
`successors/thermal-transition-admission-v1/`; the top README, original models,
freezes, earlier successors and retained outcomes were not edited by this task.

The consumer independently reconstructs all49 ordered integer-state attempts
per hour, retaining invalid diagnostics and checking the original RC useful
heat, exponential temperature response, analytic environmental-heat integral,
store losses/conversion, bounded COP, flow, HP/backup/auxiliary electricity,
physical limits, ownership, units and causal availability. Full graph admission
requires three cases×48hours×49attempts, an immutable computational source
contract, and an exclusive raw/canonical input seal supplied with a separately
trusted canonical seal SHA. No EN04 or EN03 package is imported.

Development checks passed:

- `PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s successors/thermal-transition-admission-v1/tests -v`:14 tests. Analytic constant-COP and equilibrium fixtures, charge/discharge/conservation, backup/flow/control, invalid overdelivery without reset, COP interpolation/extrapolation refusal, nonfinite and UTC domain, complete-hour and full analytic-matrix mutation checks, raw/canonical input separation, source-contract and loaded-source refusals. The full analytic unit matrix is distinct from the registered forcing worlds and uses an explicitly injected test-only contract.
- Independent EN05 reconstruction of EN04's separate authored `examples/one-hour-development.json`:49attempts verified,38valid and11refused. All derived edge values and codes agreed within the frozen proposed arithmetic tolerance1e−8; the independent RC environmental integral also matched. No full registered graph was generated or admitted.
- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3.12 -m unittest discover -s tests/unit`:21 original tests passed.
- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3.12 scripts/verify.py`:1,920 retained original rows,60 event-days,774,144 independently checked Decimal asset intervals; maximum normalized residual2.32e−14 below0.001 gate. All original failures remain retained, including20 intertemporal and12 per other arm service failures. This verifies the old study boundary, not the new thermal graph or site performance.
- `git diff --check`:passed.

Reviewed development files before any freeze:

| File | SHA256 |
|---|---|
| `thermal_admission.py` | `b7557d0369e6a7883fff07ce9dc2ca76eaf0c2fa537d225310474fc938428b76` |
| `study.py` | `ce44fa34952af47dfc576f99dc47dd2db7d6dab4569b6072a1ec557751de93ef` |
| `protocol.json` | `57857f908dda1580a538920001b5a3484507e7de05fae21b28d8866b5acfb2b2` |
| `source-contract.json` | `679c9238eab78a15a5fdb78516a5c9ed7b476d6a85729023325e890fdaf898bd` |
| `tests/test_admission.py` | `a304b58b71050471e6f448215931bf43e538e7b524332c87d05e3c183271d186` |

Paths in this table are relative to the successor. Later pre-freeze corrections
must be reported as such; this development record is not a computational seal.
The source contract currently binds EN04 implementation
`123bfb16d25d5a0bba9068183d55c1fc127a300f14e5cc47a5d97d141a3f2761`
and canonical protocol
`8c00f75dd7fb6b3ebd74ce55e19ca22a0b93370b358c98d71c5dfbe176d9119c`,
along with all original-source, v1 parent and individual forcing identities.

Next action is root review of all three computational source/protocol stages,
then source freeze, first EN04 graph capture, exclusive downstream input seals,
and first EN05 admission with exact replay. No graph-wide outcome, optimizer
performance, empirical probability or hardware-control authority is claimed.
Whole-path continuity, matched terminal stocks/temperature and full electrical
supply remain separate downstream obligations. Common modeled attainability is
separate from the downstream import-energy contrast.
