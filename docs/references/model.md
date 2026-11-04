# Model, counterfactual and ownership

Last updated: 2026-11-04

The meter is positive gross electrical demand in kW. Uncontrolled demand is a
separate channel; there is no generation or net-meter attribution. UTC intervals
are contiguous and piecewise constant, with no civil-time tariffs. Scheduling
uses 900 s intervals; the simulator checks three 300 s substeps. Claims concern
15-minute energy and peak averages, with no sub-minute ramp claim.

Thermal service is a single well-mixed buffer: E[t+1] = E[t] + COP P dt - Q[t].
E is useful thermal energy above the lower comfort bound. Q is an invented
weather/occupancy heat draw including standing losses, independent of E over
this narrow envelope. Temperature is lower_bound + E / heat_capacity. The
discrete energy quantum is 0.25 kWh; this is the declared equipment resolution,
not a relaxation of a continuous model. Constant flow within an interval makes
the energy trajectory linear. Both endpoints bound all three substeps.
The model is a transparent thermal-service fixture, not a validated building
RC model. Terminal buffer energy must equal its initial value.

Jobs have fixed power, release time, deadline, and a required integer number
of operating intervals. A noninterruptible job runs consecutively once started;
an interruptible job may pause. Charging uses delivered-energy quanta, explicitly
records charger conversion efficiency and only operates between arrival and
departure. Jobs/chargers have no separate minimum ramp or rest restriction in
the ideal equipment model. Thermal power is fully modulating in discrete
quanta, with no compressor cycling constraint. These limits must not be
generalized to equipment with minimum cycling times.

Each asset has an asset_id, physical_id, control_variable, control_owner and
model_version. Composition rejects duplicate IDs or physical control variables,
even when different systems claim ownership. Charging is an electrical load
obligation, with no discharge or simultaneous EN-03 storage control.

The reference-v1 counterfactual is fixed before treatment: a thermal thermostat
targets the initial buffer using current heat draw; jobs and charging start at
arrival and finish as early as possible. It never raises consumption in response
to event requests. The rule controller defers activity during the event subject
to a causal local safety guard, then resumes each local reference policy from
its actual state immediately after the event. The conventional scheduler uses exact finite
state dynamic programming per asset, with four cyclic coordinate-descent sweeps
for the portfolio objective. It is a feasible conventional heuristic; there is
no global-optimality claim for the portfolio. The objective is identical for
the pointwise and intertemporal arms: weighted squared aggregate power plus
0.01 times electrical energy. Event weight is 5; other intervals weight 0.02.
The pointwise arm removes only temporal coupling. Every proposal, including
this deliberately unsafe comparison, passes the independent trajectory gate;
rejected assets use the reference schedule and are explicitly counted.

Controls before the request's issue time are locked to the counterfactual.
The planning snapshot includes only forecast heat draw and known obligations.
At activation a revealed participation, communication, deadline or weather
change expires the affected envelope; affected devices switch to their local
reference policy from their actual current state. Delayed instructions also
invalidate the changed state, and fall back. The local guard uses only current
draw, current known deadlines and remaining obligation. It cannot undo an
impossible late departure; delivery violations remain in the ledger. Actual
disturbances are never passed to the scheduling optimizer. Both intervention
and reference replay exactly the same exogenous realization.

Accounting starts before the event and ends 24 h after event end. It includes
preconditioning. Positive reduction means baseline minus intervention. Rebound
is signed recovery-period intervention energy minus baseline energy. Shifted
energy is min(total positive reduction, total positive increase); net reduction
is reported separately, and called shedding only with equal completed service
and restored thermal state. Unrecovered thermal energy, unfinished charging/
jobs and worst post-event peak remain explicit at truncation. A bill is not
estimated. Initial-state changes and opt-outs invalidate offers; offered and
delivered kW are different fields.
