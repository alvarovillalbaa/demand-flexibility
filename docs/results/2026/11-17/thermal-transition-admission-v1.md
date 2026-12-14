# EN05: independent admission of the finite thermal graph

The first registered admission passed: all3cases,144hour slots and7,056ordered
state-pair attempts were independently reconstructed. Every original edge,
including all1,660refusals, is retained exactly. The graph contains5,396valid
local edges; admission reports no structural or numerical issues. This validates
the finite invented model exchange, not site dispatch or a physical device.

| Reused forcing case | Attempts | Valid local edges | Refused attempts |
|---|---:|---:|---:|
| heating-mild | 2,352 | 1,796 | 556 |
| heating-cold | 2,352 | 2,148 | 204 |
| heating-warm | 2,352 | 1,452 | 900 |
| Total | 7,056 | 5,396 | 1,660 |

The retained [admission payload](../../../../successors/thermal-transition-admission-v1/results/admission.json)
contains the complete producer cases, forcing, actions, identity and all
diagnostics, with no filtered subset. EN05 imports no EN04 or EN03 module.
It independently checks the original exponential RC useful-heat requirement,
algebraic equilibrium support, RC endpoint and environmental-heat integral;
standing/conversion storage losses; COP interpolation; compressor, backup,
pump, fan and control electricity; flow and physical bounds; causal availability,
units, ownership, source provenance and exact matrix identities. The source
floating-point sequence is reproduced for branch-sensitive on/off decisions;
the pre-freeze near-zero auxiliary-power finding and its correction remain in
the [review record](thermal-transition-admission-pre-freeze-review.md).

The coordinated source seal preceded any full graph capture. EN05's
[freeze](../../../../successors/thermal-transition-admission-v1/freeze.json)
binds7stage files,2unchanged development receipts and7related-stage identities.
The frozen successor README retains its pre-freeze narrative; this dated
receipt records subsequent registration and capture without rewriting it.
After root confirmed all three computational freezes and the first EN04 graph,
EN05 exclusively registered those exact bytes and ran admission once. Both
commands exited0 with empty stderr. First stdout/stderr/exit-code logs are
retained in `results/first-seal-capture.json` and `results/first-capture.json`.
There was no failed main attempt, retry, input replacement or outcome tuning.

| Immutable item | SHA256 or identity |
|---|---|
| EN05 freeze raw SHA | `35cbb7d16289389429ac8b95d570942361395aba204bb76ebae665794ada10b5` |
| EN04 graph raw SHA | `94513b28df5b9dff68ee2d7b9350a93165fe3636e9c65777dab0d6061fb32d9f` |
| EN04 graph canonical SHA | `b4d0c29998c16406e0b0e5c71add9b5b97c34d1f17d7b62e0633609540ef5340` |
| EN05 input-seal raw SHA | `70398f70cf4daae73dfa251ba7a39965ec651bf022343bdfcfb8de6c13074963` |
| EN05 input-seal canonical SHA | `08da8e0ce9d638f3c76b20d57602eeb6fbd27283d0abe52473b6383b33418f6a` |
| Admission raw SHA | `934e7d074f9fa29bf32d0ba1d9c728e27f7173fbbc0d9050e04d964f1fd71ec2` |
| Admission canonical SHA | `0587999cc32761080291fdbbabe17c4b061f2cd616e5bba29b92e676b8ab992f` |
| Admission ID | `36080f8d387d116bcca7e50de7f94cc2b285aff13389ef36f651ffa53ff8c6e9` |

The separately trusted seal SHA is the canonical one. It registers raw and
canonical producer bytes and cannot override the fixed computational source
contract. Admission output is6,728,079bytes. The FND sidecar raw SHA is
`b3d4911105a30e565cc76abca509ff1c7d5089b54c6f5cfd97bbff8d6d897958`.

Read-only Python3.12.14 replay reproduced the complete canonical admission
exactly. Existing FND0.1.0 validation passed structure, semantics and payload
integrity. All7sealed files,2development receipts, first-capture logs, input seal,
admission and sidecar hashes stayed unchanged. `git diff --check` passed.
Exact commands, per-case counts and hashes are retained in
[replay-format-verification.json](../../../../successors/thermal-transition-admission-v1/results/replay-format-verification.json),
raw SHA`d74cd56f36773d51cb213261ed8b0f5f2b7701870643fdad17503df442bdf451`.
The16focused development tests,21original unit tests and1,920-row original
verification were not repeated after capture; their earlier passes and all
development failures remain recorded separately.

The downstream EN03 consumer must still verify48contiguous selected valid
edges, matching initial/terminal store0kWh and zone20°C, and complete electrical
supply in every quarter-hour. The graph alone establishes neither a complete
feasible path nor an import-energy improvement. The downstream design gives
both arms the same complete feasible seed when one exists, within the same
physical domain; common attainability is separate from the grid-import-energy
contrast. These are three reused invented
worlds, with zero new measured observations or independent confirmatory units.
No empirical probability, actual-weather forecast performance, customer/device
control or operating authority is claimed. Original studies, failed surrogate
and prior negative fixed-offer findings remain unchanged. Source exports and
installations remain gated by storage policy; none occurred.
