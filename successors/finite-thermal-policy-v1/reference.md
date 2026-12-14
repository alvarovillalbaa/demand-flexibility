# Finite execution of causal thermal certificates

This additive EN05 stage consumes the immutable
[72-contract admission study](../causal-thermal-admission-v1/README.md) as data.
It asks whether a specific finite controller can execute its feasible kernels
for 48 hours on four declared forcing tapes. It does not search for new caps,
relabel old certificates, or establish performance on every disturbance tape.

The source contract binds the full 72 outer analysis records, their selected
kernel roles, the shared physical card and 25 transitive source files. Every
weather, information and checkpoint alternative describes the same hypothetical
asset `t2-heating-plant-001` and control `heat-pump-and-thermal-store`. EN04 remains
the ancestry owner. No actuator permission is granted; the dedicated thermal
store stays disabled at zero capacity. No EN03/site admission is implied.

## Physical model and observation order

The one-zone model retains C = 5 kWh/K, H = 0.2 kW/K and dt = 0.25 h.
For held useful heat q, outdoor temperature o and internal gain g, define
theta = o + (g + q)/H and E = exp(H dt/C) = exp(1/100). Then

```
T_next = theta + (T - theta)/E
integral(T ds) = theta dt + (T - theta) C/H (1 - 1/E)
Delta U = C (T_next - T)
Q_envelope = H [o dt - integral(T ds)]
Delta U = q dt + g dt + Q_envelope
```

The envelope channel is signed positive into the zone. Both endpoint
temperatures bound the continuous monotone trajectory within a held quarter.
Heat-pump heat is min(q, 16 kW); backup is max(q - 16 kW, 0). Compressor
electricity is heat-pump heat divided by the retained outdoor-dependent COP.
Controls consume 0.02 kW even when q = 0; every strictly positive q also consumes
0.20 kW active auxiliaries, including arbitrarily small positive commands.
Useful heat equals compressor work plus absorbed ambient heat plus backup heat.
The 35/30 C water loop requires flow q/(4.18 * 5) kg/s, at most 2 kg/s.
The first-day event covers indices 72 through 79. Other quarters retain 13 kW.

The controller reads its carried starting-temperature enclosure and the
published nominal forcing/bounds. `observe_current` also receives the current
realization before selecting heat. `commit_event_heat` receives it only outside
the event; `commit_all_heat` never receives it before selection. In a committed
quarter the executor selects q before it reveals actual o and g to the plant.
The pure selector has no tape name, future realizations or hidden current
observation. A zero-width nominal box is already known before selection.
The recorded allowed-input digest lets the checker reconstruct this boundary.
The executor rejects forcing centers or corners that cannot be represented
exactly at control precision 100, so the plant and rational coefficient audit
receive identical literal forcing values. The registered source values satisfy
that requirement.

## Registered policy and tapes

Both capped and 13 kW uncapped arms use the same policy. It first derives an
inward heat window that maps the **whole** carried numerical state interval,
under all currently allowed forcing values, into the next source inner kernel.
It selects exactly zero only if zero belongs to that strict window; otherwise
it selects a finite Decimal100 midpoint within that window. This is a viability
witness, not an energy optimum, thermostat validation or cycling model.

There are 72 contracts times four tapes times two arms: 576 retained slots and
288 paired slots. Tapes are nominal center, cold/low corner, warm/high corner,
and alternating low on even indices and high on odd indices. Nominal boxes
make all four labels duplicate tapes; labels are not independent samples.
The six source full-cap negatives remain unavailable in both arms on every
tape. A favorable sampled corner cannot overturn their robust contract status.

Private Decimal100 contexts bound E using adjacent representable neighbors of
its correctly rounded value; exact rational affine extrema then propagate the
whole numerical interval with directed final rounding. The Decimal100 point is
only a numerical representative. It is carried without snapping or resetting,
including across node 176 (44 h) into the last four hours. Power and energy
channels use private Decimal64 contexts and outward intervals. A 1e-40 support
threshold diagnoses arithmetic residuals; it never widens a positive physical
checkpoint band or a strict comfort/kernel/cap constraint.

The point zone-energy change uses the difference between consecutive rounded
Decimal100 point states. Its companion interval encloses the true analytic
change from the carried starting interval. These have distinct meanings: for
an extremely small positive command the point state can round to its previous
value, so its zero point-energy change can lie outside a strictly positive
analytic interval. The checker verifies both definitions and the point-ledger
residual separately; it does not assert that this rounded point ledger is an
exact physical trajectory. All other interval and service claims keep their
stated outward enclosure meaning.

For epsilon greater than zero, a missing inward command or a failed strict
physical/kernel/checkpoint gate produces a retained unresolved prefix. For
epsilon zero **only**, if the inward window at a checkpoint is empty, an
outward-window midpoint may be attempted against the same singleton target
20 C. This fallback is restricted to an observed current quarter or a known
zero-width nominal box. Its full resulting enclosure must lie within 1e-40 of
the singleton. It marks numerical support only and makes strict service false.
At node 176 that qualified enclosure is carried forward, never replaced with
20 C. A nonzero committed disturbance box cannot use this fallback.

Completion, numerical support and strict path service are separate booleans.
Numerically supported epsilon-zero delivery is not exact recovery. Paired
energy differences are descriptive when either arm lacks strict service.
Point differences and outward interval differences are separate. For each
channel the latter is [capped.low - uncapped.high, capped.high - uncapped.low];
an interval containing zero cannot certify the direction of an energy change,
even when both service gates pass.
Every prefix, unavailable pair and error remains in the first result.

## Exact rational-command endpoint audit

There is a sharper analytic check for literal finite rational commands in this
particular held-input model. Let a = exp(-1/100), T_0 = 20, and let each realized
o_j, g_j and emitted q_j be the recorded rational number. Then theta_j is
rational, and repeated substitution gives our derivation

```
T_N - 20 = (1 - a) sum_{j=0}^{N-1} (theta_j - 20) a^(N-1-j).
```

The Hermite-Lindemann corollary makes a transcendental, because -1/100 is a
nonzero algebraic number. A nonzero polynomial with rational coefficients
cannot vanish at a transcendental number. Therefore **T_N is exactly 20 if
and only if every theta_j is exactly 20**. The theorem is documented by
[Manuel Eberl's Archive of Formal Proofs entry](https://isa-afp.org/entries/Hermite_Lindemann.html).
The [Popescu author abstract](https://arxiv.org/abs/2306.14352v2) states the
more general exponential independence theorem. Only the entry and abstract
were inspected for this stage; no local Isabelle proof build was performed.

At both checkpoint prefixes the implementation and independent checker rebuild
the chronological reduced rational coefficients from the literal q strings
and realized forcing. They retain their count, ordered canonical digest and
first nonzero coefficient. Any nonzero coefficient proves failure of **exact**
20 C for that emitted sequence, even if a rounded state prints `20` or an
interval includes 20. An all-zero sequence is the positive identity control.
Replacing a with a rational approximation permits nonzero polynomial
cancellation; that numerical substitution cannot prove this analytic result.

This theorem supplies no quantitative lower error bound. It is specific to the
constant-coefficient, equal-quarter, held rational-input model and initial
20 C state. It does not cover symbolic real-valued actuator decoders, non-held
commands, irrational realized forcing, all physical control systems, or prove
that another exact hold-at-20 policy is infeasible. Adaptive commands are still
rational along each realized tape. Our application of the theorem and the
software coefficient audit are not a formal verification of this program.

## Evidence boundary

Nine scientific files are sealed before the first registered execution. The
first attempt acquires an atomic immutable claim before any execution. A failed
or interrupted attempt retains that claim and cannot be silently restarted.
The first output is immutable; later corrections require a new version. A
hard serialization bound can instead produce an explicit failure diagnostic
stating that full trace retention failed. Standard-library authored tests and an independent Taylor-bound
checker evaluate arithmetic, causality, ledgers, identities and outcome gates.
Exact replay checks software determinism only. There are no field measurements,
new independent confirmation units, optimized energy savings, hardware trials,
provider integrations, physical controls or publication in this stage.
