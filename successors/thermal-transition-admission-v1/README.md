# Independent thermal-transition admission v1

EN05 reconstructs EN04's finite, data-only thermal graph for the question of
joint thermal-store/site-battery dispatch. No EN04 or EN03 code is imported.
This successor preserves every original study and the earlier fixed-trajectory
thermal exchange, including the failed surrogate and negative energy findings.

The registered domain is three reused invented forcing schedules,48 contiguous
hourly intervals each, and all49 ordered integer-store transitions0..6kWh per
hour:7,056 attempts. Temperature starts and is held at20°C. Each invalid attempt
retains its action, power, state, temperature, refusal codes and original first
validation error. Admission checks numerical consistency of this graph; it
does not assert that every attempted edge is feasible.

The independent reconstruction uses constant-input RC physics. With fixed20°C,
required useful heat agrees with `max(0,H*(20−Tout)−internal_gains)`. For on/off
and negative-production branches, EN05 independently reproduces the source's
free-temperature exponential step and `−expm1/H` heat gain, and refuses if its
requirement differs from the algebraic value beyond arithmetic support. This
preserves branch-sensitive pump/fan electricity even when production is tiny;
there is no clipping or invented equipment deadband. The exponential RC
endpoint and analytic environmental-heat integral are checked separately.
Store standing loss occurs before conversion:
`E_after=E_before*(1−loss_rate*dt)+dt*(eta_c*charge−discharge/eta_d)`.
Charging a positive-stock self-loop therefore consumes heat. Total store loss
includes standing loss, charging loss and discharge-conversion loss. Heat-pump
and backup production, bilinear bounded COP, flow from4.18kJ/(kg K), compressor,
resistance backup, pump, fan and continuously enabled control electricity are
all reconstructed. Auxiliary electricity is outside the useful thermal volume.
Negative required production retains the derived overdelivery and changed
temperature and is refused; it is never repaired into a20°C edge.

The1e−8 comparisons support agreement of independently evaluated floating-point
arithmetic, not metrology, physical uncertainty or empirical validation. Units
are kW, kWh/kWh_th,°C,kg/s and canonical UTC-second timestamps. The retained
source contract restricts timestamps to `YYYY-MM-DDTHH:MM:SSZ`; aware-offset or
subsecond representations are not part of this fixed source dataset. All
weather, gains and prices are invented scheduled inputs available at t0.

`source-contract.json` pins the exact producer implementation, producer protocol,
original source manifest, original freeze, retained v1 input and all three
plant/scenario/forcing identities. `thermal_admission.py` pins that contract's
file SHA and refuses loaded-source drift. An exclusive input seal records raw
and canonical graph hashes after first EN04 capture and before first EN05
capture. The public API additionally requires the seal's independently trusted
canonical SHA; a caller's matching self-hashes cannot replace the computational
contract. The admission payload preserves the complete `cases[].hours[].edges`
without filtering. `admitted`, `admission_status`, `issues` and `counts` describe
the admission, and `admission_id` binds its canonical contents.

The consumer must select48 contiguous valid edges, start at store state0 and
finish at0, preserve fixed20°C, and supply all electrical demand in every
downstream site interval. No state resets, interpolation, pointwise union,
probability, controller authority or physical-device claim follows from a graph.
The jointly optimized and decoupled downstream arms share a complete feasible
seed and the same physical domain. Common attainability/infeasibility is
reported separately from the primary contrast in total grid-import energy;
coupling is not assumed to create a feasibility advantage.

Run focused analytic and mutation tests from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s successors/thermal-transition-admission-v1/tests -v
```

`tests/fixtures/one-hour-development-admission.json` is an authored analytic
constant-COP3 fixture for downstream algorithm development. It verifies49
attempts but explicitly has `admitted:false`; it cannot stand in for the
registered3×48 study. The complete-matrix unit fixture is also authored constant
forcing with an explicitly injected test-only contract. It is not a registered
forcing-world capture or evidence of site dispatch performance.

No main graph/admission capture or freeze has occurred yet. After root review
and all three computational freezes, use the offline driver:

```sh
PYTHONDONTWRITEBYTECODE=1 python3.12 successors/thermal-transition-admission-v1/study.py seal --graph ../thermal-efficiency/successors/thermal-transition-graph-v1/results/graph.json --out successors/thermal-transition-admission-v1/input-seal.json
PYTHONDONTWRITEBYTECODE=1 python3.12 successors/thermal-transition-admission-v1/study.py run --graph ../thermal-efficiency/successors/thermal-transition-graph-v1/results/graph.json --seal successors/thermal-transition-admission-v1/input-seal.json --seal-sha256 TRUSTED_CANONICAL_SEAL_SHA --out successors/thermal-transition-admission-v1/results/admission.json
PYTHONDONTWRITEBYTECODE=1 python3.12 successors/thermal-transition-admission-v1/study.py replay --graph ../thermal-efficiency/successors/thermal-transition-graph-v1/results/graph.json --seal successors/thermal-transition-admission-v1/input-seal.json --seal-sha256 TRUSTED_CANONICAL_SEAL_SHA --out successors/thermal-transition-admission-v1/results/admission.json
```

The seal command reports both its canonical and file SHA; the public API uses
the canonical one. Source unavailability refuses before capture without a
substitute. Writes are exclusive, and a denial is retained rather than filtered
or replaced. The FND sidecar records payload integrity; it cannot establish
thermal or site-bus service. Source exports, installations, commits and operating
actions remain outside this work.
