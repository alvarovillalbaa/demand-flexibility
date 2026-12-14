# Plant-derived whole-trajectory offers

Last updated: 2026-11-16

This EN-05 successor consumes an immutable EN-04 thermal response file and
**independently recomputes its heating physics**. It does not reinterpret the
producer as the old constant-COP thermal buffer, import a sibling package, or
accept a producer's feasibility label as the calculation.

For each hourly command, the consumer computes
`E_next=(1-loss*dt)E+dt(eta_charge*charge-discharge/eta_discharge)`,
`Q_useful=Q_heatpump+Q_backup+discharge-charge`, and
`T_next=T_equilibrium+(T-T_equilibrium)exp(-H*dt/C)`, where
`T_equilibrium=T_out+(internal+Q_useful)/H`.
Electrical power is heat-pump heat divided by bounded bilinear COP, plus backup
and the original pump/fan/control loads. The independently integrated RC
environmental exchange and a private high-precision Decimal ledger check
conservation, including store losses, ambient heat and auxiliary heat rejected
outside useful service. The Decimal context does not inherit caller settings.

All nine programs retain actual computed temperature, shortfall, comfort,
inventory, power and any uncomputed/failure rows. Original response agreement
uses the preregistered absolute tolerance. A complete offer needs both matched
arms to meet the original service and terminal store/zone-energy obligations.
Whole-source identity, forcing, intervals, hardware, thresholds and physical
control ownership are checked; scenarios do not create additional assets.

The offer includes its selection issue/deadline, exact event, complete recovery
and 48-hour action/power trajectory. Signed rebound is treatment minus baseline
electrical kWh during the 24 hours after the event. Event relief and net energy
reduction are separate metrics: load shifting is not an efficiency claim.
No per-slot mixing of different trajectories or invented probability is allowed.

From this repository, with existing Python:

```sh
PYTHONPATH=src:successors/thermal-offer-exchange-v1 python3 -m unittest discover -s successors/thermal-offer-exchange-v1/tests -q
PYTHONPATH=src:successors/thermal-offer-exchange-v1 python3 successors/thermal-offer-exchange-v1/thermal_offer.py --producer PRODUCER.json --expected-sha256 RAW_SHA256_FROM_PRODUCER_ARTIFACT --out successors/thermal-offer-exchange-v1/results/offers.json
```

The CLI requires the local reviewed `freeze.json`, bounds and strictly parses
the caller-selected file, verifies its exact raw-byte digest, and refuses old
output paths. It emits the payload and an FND-01 0.1 artifact sidecar. The pure
`make_offers` API instead identifies its already-parsed input with a canonical
digest; file and canonical digests are explicitly different fields. Loaded
source drift fails before computation. Imported-bytecode/interpreter trust and
source authenticity remain outside these file checks.

All three weather forcings are known at start in this scheduled-input/oracle
study. All parameters are hypothetical, and the result is not equipment
validation, an empirical forecast score, a population effect or dispatch
authority. A malformed physical action stops that program with the remaining
intervals explicitly uncomputed; service/terminal failures remain denied.
The old EN-05 buffer model, studies and original negative findings are unchanged.

The [first offers](results/offers.json) admit 3/3 whole trajectories and all
6/6 matched programs. Signed results are conditional on this invented model:

| Forcing | Event relief, kW | 24h rebound, kWh | 48h electricity change, treatment−baseline kWh |
| --- | ---: | ---: | ---: |
| Mild | 0.156166 | +1.855994 | +0.257852 |
| Cold | 0.177802 | +2.283129 | −0.068378 |
| Warm | 0.139003 | +0.915071 | +0.862109 |

The three clipping diagnostics are denied. Their computed prefixes contain
44, 43 and 46 hours respectively; the remaining 4, 5 and 2 hours are uncomputed
after invalid storage commands. The prefixes show thermal-service failures;
mild/cold also leave the comfort band. No complete diagnostic terminal state
is invented. [Verification](../../docs/results/2026/11-16/thermal-offer-exchange-v1-verification.json)
records exact original-response agreement and preserves these negative rows.
The [site-bus consumer](../../../energy-orchestration/successors/thermal-dispatch-exchange-v1/README.md)
determines whether electricity can actually supply an admitted thermal demand.
