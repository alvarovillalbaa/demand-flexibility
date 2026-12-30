# demand-flexibility

<!-- project-family:start -->
> **Project family:** [Engineering Research](https://github.com/alvarovillalbaa#engineering-research) · **Area:** Energy
<!-- project-family:end -->

Use the [source register](SOURCES.md) for new work. Run `python3 -B successors/source-layout-v2/study.py replay` to check the [version 2 study](successors/source-layout-v2/README.md). Before running historical commands below, [stage the published layout](docs/runbooks/frozen-replay.md). Commands that need Git use the pinned revision in the guide.

Last updated: 2026-12-04

EN-05: offline, service-constrained demand-flexibility SDK and synthetic
counterfactual benchmark. Python 3.11+; standard library only.

Use the [portable export launcher](tools/README.md) to replay archived
verification commands on systems with a different temporary directory.

Reserving hours 0–21 matches all 24 hours with two backup
outages, including the exact opening-stock sets. Allowing
separated outages costs one guaranteed restricted hour in
three of the 24 modeled cases.
[Findings](docs/results/2026/12-04/thermal-recovery-two-backups-findings.md) ·
[Verification](docs/results/2026/12-04/thermal-recovery-two-backups-verification.json)

With one backup outage detected before the affected command, reserving
hours 0–21 matches the all-hour restricted-hours guarantee in the 24
modeled cases. Notice after commanding gives the meter-only guarantees.
[Findings](docs/results/2026/12-04/thermal-recovery-calendar-loss-findings.md) ·
[Verification](docs/results/2026/12-04/thermal-recovery-calendar-loss-verification.json)

A fixed stock-read calendar matches the adaptive worst-case read count
in all 24 modeled thermal recovery cases. A single calendar covering
all plants, caps and meter error levels needs 20 of the 24 hours.
[Findings](docs/results/2026/12-04/thermal-recovery-fixed-calendar-findings.md) ·
[Verification](docs/results/2026/12-04/thermal-recovery-fixed-calendar-verification.json)

At ±100 W meter error, restoring each plant's exact-stock restriction
guarantee takes 13–19 exact backup reads at 250 W headroom and at most
two at 25 or 100 W. Every case needing one adaptive read also admits a
fixed time for that read.
[Findings](docs/results/2026/12-04/thermal-recovery-meter-backup-findings.md) ·
[Verification](docs/results/2026/12-04/thermal-recovery-meter-backup-verification.json)

With achieved power reported to ±25 W, the modeled controller
preserves the 6, 9 and 13-hour restriction guarantees at 25,
100 and 250 W of headroom without interior stock readings.
The tightest meter tolerance for preserving every fresh-stock
guarantee is 29.683–29.684 W in the cold case at 100 W headroom.
[Findings](docs/results/2026/12-03/thermal-recovery-meter-readout-findings.md) ·
[Verification](docs/results/2026/12-03/thermal-recovery-meter-readout-verification.json)

Two possible reading losses reduce the common restriction-hour
guarantees to 4, 7 and 11 at 25, 100 and 250 W of extra
headroom. One two-reading burst and two losses anywhere give
the same exact opening-stock intervals at the tested caps.
[Findings](docs/results/2026/12-03/thermal-recovery-two-readings-findings.md) ·
[Verification](docs/results/2026/12-03/thermal-recovery-two-readings-verification.json)

For one missing stock reading without advance notice, all 69
previously feasible recovery caps stay within their announced-outage
enclosures. Seventeen minima agree exactly and 52 agree within
1 mW. The common restriction guarantees remain 5, 8 and 12
hours at 25, 100 and 250 W of extra headroom.
[Findings](docs/results/2026/12-03/thermal-recovery-unannounced-reading-findings.md) ·
[Verification](docs/results/2026/12-03/thermal-recovery-unannounced-reading-verification.json)

With one announced missing stock reading, 17 of 72 previously
feasible recovery thresholds are unchanged, 52 need more
power and three are infeasible at full plant power. With 25, 100 and
250 W of extra headroom, the common restriction-hour guarantees
fall to 5, 8 and 12 from 6, 9 and 13.
[Findings](docs/results/2026/12-03/thermal-recovery-missing-reading-findings.md) ·
[Verification](docs/results/2026/12-03/thermal-recovery-missing-reading-verification.json)

With a planning budget for restricted hours and exact hourly stock,
two reserve controllers preserve all 72 minimum recovery peaks.
The guarded energy rule saves electricity on 23 of 30 archived
tapes and 65 of 75 cases in the one-hour-budget sweep. The
simpler minimum-stock rule saves on 66 of those 75 cases.
[Findings](docs/results/2026/12-03/thermal-recovery-reserve-energy-findings.md) ·
[Verification](docs/results/2026/12-03/thermal-recovery-reserve-energy-verification.json)

Local feeder clipping and exact hourly stock feedback preserve all 72
minimum recovery peaks without restriction announcements or a known
restriction count. The stock-only rule uses more recovery electricity on
21 of 30 matched plant trajectories, by up to 0.3624 kWh.
[Findings](docs/results/2026/12-03/thermal-recovery-local-cap-findings.md) ·
[Verification](docs/results/2026/12-03/thermal-recovery-local-cap-verification.json)

Across three heating cases, an additional 25, 100 or 250 W
above each case's no-restriction recovery minimum covers up to
6, 9 or 13 hours at baseline feeder power, respectively, in any
placement within the recovery window. The late continuation
adjusts discharge to the remaining inventory.
[Findings](docs/results/2026/12-02/thermal-recovery-headroom-findings.md) ·
[Verification](docs/results/2026/12-02/thermal-recovery-headroom-verification.json)

The mild heating case needs about 107 W above its physical
minimum peak to match baseline recovery electricity and about
9 W to match electricity over the event and recovery together.
All three save electricity over the full 48 hours at their
physical minimum peaks.
[Study](successors/thermal-recovery-parity-v1/README.md) ·
[Findings](docs/results/2026/12-02/thermal-recovery-parity-findings.md) ·
[Verification](docs/results/2026/12-02/thermal-recovery-parity-verification.json)

Optimizing electricity at the minimum 24-hour heating recovery peak
brings the cold and warm cases below baseline use. The mild case
requires at least 0.329 kWh above baseline at its minimum peak and
uses at least 0.168 kWh less with a 25% higher cap.
[Study](successors/thermal-recovery-energy-v1/README.md) ·
[Findings](docs/results/2026/12-02/thermal-recovery-energy-findings.md) ·
[Verification](docs/results/2026/12-02/thermal-recovery-energy-verification.json)

With 25% extra feeder headroom and ten restored minutes at the
inferred warning, charging in steps through 500 W recovers all
11 event-aware and 6 selected-reserve misses. Full-power on/off
control recovers 8 and 3 under the same conditions.
[Study](successors/workplace-ev-power-steps-v1/README.md) ·
[Findings](docs/results/2026/12-02/workplace-ev-power-steps-findings.md) ·
[Verification](docs/results/2026/12-02/workplace-ev-power-steps-verification.json)

With the original post-event feeder limit, higher charger power
recovers no additional missed workplace days across the tested
cuts and restored windows. At the inferred warning, 25% extra
feeder headroom and five restored minutes recover all 11
event-aware misses at a common charger rate of 8.654 kW.
[Findings](docs/results/2026/12-02/workplace-ev-charger-rescue-findings.md) ·
[Verification](docs/results/2026/12-02/workplace-ev-charger-rescue-verification.json)

With ten minutes restored, the last common recovery cut for the
11 event-aware misses moves from before 11:06:06 to 11:07:39.655
when sessions can resume within their restored windows. The full
15-minute restoration moves it to 11:12:39.655.
[Findings](docs/results/2026/11-28/workplace-ev-rescue-clock-findings.md) ·
[Verification](docs/results/2026/11-28/workplace-ev-rescue-clock-verification.json)

Starting recovery at 11:00, restoring ten minutes to the modeled
deadlines completes all 11 missed event-aware days at the inherited
feeder limit. Waiting for the visible deficit leaves two days short
even at their recorded departures. Those days need 500–588 W more.
[Study](successors/workplace-ev-deadline-rescue-v1/README.md) ·
[Findings](docs/results/2026/11-28/workplace-ev-deadline-rescue-findings.md) ·
[Verification](docs/results/2026/11-28/workplace-ev-deadline-rescue-verification.json)

Matching baseline thermal inventory within 24 hours yields minimum
recovery peaks of 1.986, 1.093 and 0.569 kW in the cold, mild and
warm offers. All preserve the original event and hourly heat service.
[Study](successors/thermal-recovery-deadline-v1/README.md) ·
[Findings](docs/results/2026/11-28/thermal-recovery-deadline-findings.md) ·
[Verification](docs/results/2026/11-28/thermal-recovery-deadline-verification.json)

At 11:00, seven of eleven missed event-aware days can still
complete. Four need the existing feeder and three need up to
148 W more. Four are already blocked by individual rate limits.
Waiting for the visible deficit raises the maximum required
boost to 1.669 kW across the seven recoverable days.
[Study](successors/workplace-ev-rescue-cap-v1/README.md) ·
[Findings](docs/results/2026/11-27/workplace-ev-rescue-cap-findings.md) ·
[Verification](docs/results/2026/11-27/workplace-ev-rescue-cap-verification.json)

On all 11 originally feasible days missed by event-aware charging,
the executed schedule lost feasible recovery before the last arrival.
The arrived-request deficit appeared a median 16.91 minutes later.
Eager charging attained the initial shortfall bound on all 398 days.
[Study](successors/workplace-ev-prefix-loss-v1/README.md) ·
[Findings](docs/results/2026/11-27/workplace-ev-prefix-loss-findings.md) ·
[Verification](docs/results/2026/11-27/workplace-ev-prefix-loss-verification.json)

A recovery reserve selected using earlier dates completes 368 versus
363 days at 6.6 kW with 15-minute shorter windows and after-event
headroom. Complete days with no event charging fall from 196 to 159.
[Study](successors/workplace-ev-recovery-guard-v1/README.md) ·
[Findings](docs/results/2026/11-27/workplace-ev-recovery-guard-findings.md) ·
[Verification](docs/results/2026/11-27/workplace-ev-recovery-guard-verification.json)

With caps learned from earlier dates and requests revealed at arrival,
post-event headroom retains 100 of 101 and 196 of 199 full-service
zero-event days at 3.3 and 6.6 kW, respectively, under 15-minute
shorter windows. The replanner still misses 11 feasible service days
at 6.6 kW that eager charging completes.
[Study](successors/workplace-ev-arrival-dispatch-v1/README.md) ·
[Findings](docs/results/2026/11-27/workplace-ev-arrival-dispatch-findings.md) ·
[Verification](docs/results/2026/11-27/workplace-ev-arrival-dispatch-verification.json)

With workplace charging windows shortened by 15 minutes, 25% extra
post-event feeder power still permits zero event charging on 81 of 414
site-days at 3.3 kW per session and 113 at 6.6 kW. Pre-event margin
alone leaves zero event-free days at that advance.
[Study](successors/workplace-ev-deadline-reserve-v1/README.md) ·
[Findings](docs/results/2026/11-27/workplace-ev-deadline-reserve-findings.md) ·
[Verification](docs/results/2026/11-27/workplace-ev-deadline-reserve-verification.json)

The hourly retention repair also protects the daily peak on
all 95 complete CoSSMic days. The two open dates close when
the alternative state is compared with the full recorded
daily peak. The August 13 signed net comparison has an exact
worst modeled difference of about −0.005364 kW².
[Findings](docs/results/2026/11-27/ev-hourly-peak-findings.md) ·
[Verification](docs/results/2026/11-27/ev-hourly-peak-verification.json)

Hourly retention from 0.625 to 0.875 exposes two closing
increases in the fixed-retention repair. An adjustment along
the archived schedule directions protects all 95 daily
closings and retains 4.348% of the electrical reference
reduction. A same-hour comparison certifies 93 daily peaks.
[Study](successors/ev-hourly-retention-v1/README.md) ·
[Findings](docs/results/2026/11-27/ev-hourly-retention-findings.md) ·
[Verification](docs/results/2026/11-27/ev-hourly-retention-verification.json)

Between the seven retention anchors, the earlier partial schedules
raise six closing states and four subsequent daily peaks. A repair
along the inherited directions certifies all 95 complete days and
retains 2.837% of the electrical reference reduction.
[Study](successors/ev-thermal-retention-v1/README.md) ·
[Findings](docs/results/2026/11-26/ev-thermal-retention-findings.md) ·
[Verification](docs/results/2026/11-26/ev-thermal-retention-verification.json)

Requiring the chronological thermal peak and closing state to
stay at or below the recorded values retains 9.01% of the reference
event peak reduction with partial schedules. It reduces the
event peak on three of 73 CoSSMic charging days and guards
both modeled power boundaries across all 95 complete days.
[Study](successors/ev-thermal-guard-v1/README.md) ·
[Findings](docs/results/2026/11-26/ev-thermal-guard-findings.md) ·
[Verification](docs/results/2026/11-26/ev-thermal-guard-verification.json)

At 75% hourly retention, 19 of 95 complete CoSSMic days have
a larger chronological gross thermal proxy peak under the schedules
selected by isolated-day certificates. Eighteen of the 19 have
unchanged local charging. The largest increase is 0.369 kW².
[Study](successors/ev-thermal-carry-v1/README.md) ·
[Findings](docs/results/2026/11-26/ev-thermal-carry-findings.md) ·
[Verification](docs/results/2026/11-26/ev-thermal-carry-verification.json)

At two extra charging hours, squared-load scheduling and weighted
thermal checks find a jointly nonincreasing gross and net thermal
proxy on 72 of 73 days, up from 62 with the original schedule.
The remaining day has a positive necessary bound of 5.85e-11 kW²
under the inherited electrical constraints.
[Study](successors/ev-squared-load-v1/README.md) ·
[Findings](docs/results/2026/11-26/ev-squared-load-findings.md) ·
[Verification](docs/results/2026/11-26/ev-squared-load-verification.json)

With two extra hours of modeled EV availability, nine of 73
CoSSMic days have a higher periodic gross-load thermal proxy
for some hourly retention despite preserving the gross electrical
peak ceiling. The other 64 have continuous nonincrease certificates.
[Study](successors/ev-thermal-rebound-v1/README.md) ·
[Findings](docs/results/2026/11-26/ev-thermal-rebound-findings.md) ·
[Verification](docs/results/2026/11-26/ev-thermal-rebound-verification.json)

Giving the EV feeder 25% extra power only after 11:00 raises zero
charging during 09:00–11:00 from 32 to 144 days at 3.3 kW and from
34 to 157 days at 6.6 kW. Pre-event headroom alone adds no zero
days. The result uses exact continuous before and after limits on
the inherited 414 site-days.
[Study](successors/workplace-ev-asymmetric-cap-v1/README.md) ·
[Findings](docs/results/2026/11-25/workplace-ev-asymmetric-cap-findings.md) ·
[Verification](docs/results/2026/11-25/workplace-ev-asymmetric-cap-verification.json)

Under the minimum uniform charging cap outside 09:00–11:00, zero
event charging is attainable on 32 of 414 workplace site-days at
3.3 kW per session and 34 at 6.6 kW. With 25% extra outside capacity,
these counts rise to 144 and 157.
[Study](successors/workplace-ev-feeder-v1/README.md) ·
[Findings](docs/results/2026/11-25/workplace-ev-feeder-findings.md) ·
[Verification](docs/results/2026/11-25/workplace-ev-feeder-verification.json)

On 414 workplace site-days with qualifying recorded sessions overlapping
09:00–11:00, a zero event charging peak is possible on 163 days under
a 3.3 kW per-session cap and 284 under 6.6 kW. The zero counts agree
with greatest feasible precharge and under the worst service-feasible
start state, while the minimum positive cap can rise by up to 754 W.
[Study](successors/workplace-ev-notice-v1/README.md) ·
[Findings](docs/results/2026/11-25/workplace-ev-notice-findings.md) ·
[Verification](docs/results/2026/11-25/workplace-ev-notice-verification.json)

The exact EV peak trade-off enforces the recorded whole-day peak.
With six extra hours, all 18 higher post-event peaks in the earlier
schedules are avoidable at the same minimum evening peak. With two
extra hours, limiting the later peak costs 16 W of evening reduction
on one of 73 analyzed days.
[Study](successors/ev-rebound-frontier-v1/README.md) ·
[Findings](docs/results/2026/11-25/ev-rebound-frontier-findings.md) ·
[Verification](docs/results/2026/11-25/ev-rebound-frontier-verification.json)

The chronological EV study tests four charging rules under the same
two-hour availability assumption. Giving priority to hours outside the
event lowers the evening peak on 13 of 73 charging days and matches the
hindsight minimum on eight of those days. It raises the evening peak
on three other days.
[Study](successors/causal-ev-shift-v1/README.md) ·
[Findings](docs/results/2026/11-25/causal-ev-shift-findings.md) ·
[Verification](docs/results/2026/11-25/causal-ev-shift-verification.json)

The [metered EV shifting study](successors/metered-ev-shift-v1/README.md)
binds four measured feeds from the EN-03 archive. With up to two
additional hours, modeled evening peaks fall on 13 of 73 charging days.
Six hours give the same evening minimum on every day and raise
the post-event peak more often under the selected schedules.
[Findings](docs/results/2026/11-25/metered-ev-shift-findings.md) ·
[Verification](docs/results/2026/11-25/metered-ev-shift-verification.json)

The [joint forcing-report study](successors/joint-forcing-v1/README.md)
transfers the 25 earlier thresholds to the two-error plane. Four
previously excluded roles now pass at their original caps with 0.1 kW
commands. Their common equal-error bracket with a bounded state
decoder is 16.2598–16.3086% of each signal halfwidth.
[Findings](docs/results/2026/11-25/joint-forcing-findings.md) ·
[Verification](docs/results/2026/11-25/joint-forcing-verification.json)

The [lattice obstruction analysis](successors/forcing-lattice-obstruction-v1/README.md)
shows that heat-command resolution lowers the necessary sensor-error
ceiling in nine synthetic cases. A 0.1 kW quantum lowers the ceiling
from 99.9967% to 74.9967% of the signal halfwidth in the three
affected 0.1 kW cases.
The [full-horizon search](successors/forcing-threshold-v1/README.md)
reaches 100 brackets across 25 roles, two sensing channels and two state
decoders. The two reporting channels agree on all brackets in this cohort.
[Findings](docs/results/2026/11-25/forcing-threshold-findings.md) ·
[Verification](docs/results/2026/11-25/forcing-threshold-verification.json)

The [bounded-report successor](successors/noisy-forcing-v1/README.md) retains all
25 added certificates with up to ±0.50 K of outdoor-temperature error or
±0.10 kW of internal-gain error in the synthetic cohort. Ten use their
original electrical cap and fifteen use the 13 kW comparison. The two
channels have identical audited sets at both tested error levels.
[Findings](docs/results/2026/11-24/noisy-forcing-findings.md) ·
[Verification](SOURCES.md#noisy-forcing-verification)

The [partial forcing successor](successors/partial-forcing-v1/README.md)
tests reading just outdoor temperature or just internal gain during
previously committed quarters. Either signal certifies 25 previously
obstructed roles, including ten at their original cap and fifteen at
13 kW. Both signals produce the same audited sets on this cohort.
[Findings](docs/results/2026/11-24/partial-forcing-findings.md) ·
[Verification](SOURCES.md#partial-forcing-verification)

The [lattice-feedback successor](successors/lattice-feedback-v1/README.md)
now certifies 97 roles at their original event cap and 183 at the 13 kW reference
budget per state decoder, retaining all 576 roles and both decoder variants.
The [findings](docs/results/2026/11-21/lattice-feedback-findings.md) separate
constructive policies, ideal-lattice obstructions and parent-role absences.
Both complete runtime replays, independent audit and artifact checks pass;
the [verification receipt](SOURCES.md#lattice-feedback-verification)
records preservation and proof limits. No physical delivery or energy saving
is established; the older sampled finite-policy capture remains deferred.

The additive [lattice-hold policy](successors/lattice-hold-v1/README.md) now
quantifies finite useful-heat resolution over all original forcing paths.
Its [576-role findings](docs/results/2026/11-21/lattice-hold-findings.md) retain
89 positive-band certificates, 463 policy refutations and 24 unavailable roles.
All certificates use the 13 kW reference budget; none delivers the source
event-cap offer. This is a distinct memoryless policy, with no savings or
physical validation claim. The prepared state-feedback capture remains pending.

The additive [plant-derived offer exchange](successors/thermal-offer-exchange-v1/README.md)
independently computes original EN-04 plant responses and exports whole thermal
trajectories to EN-03. All three modeled offers pass thermal admission; site-bus
delivery still limits their applicability. This preserves the original buffer study.

The subsequent [transition admission](docs/results/2026/11-17/thermal-transition-admission-v1.md)
independently reconstructs all 7,056 EN-04 transitions and preserves valid and
refused attempts for EN-03 joint thermal/battery optimization. It checks RC heat,
storage losses, COP, branch-sensitive auxiliaries and exact source identities
without importing a producer model. Admission passed; full site feasibility and
the energy contrast remain downstream claims with their own retained evidence.

The additive [causal thermal admission](successors/causal-thermal-admission-v1/README.md)
now preserves continuous zone state and the timing of current-forcing information.
Its [72-case findings](docs/results/2026/11-17/causal-thermal-admission-v1-findings.md)
retain six certified checkpoint obstructions alongside 66 feasible alternatives.
These are different contracts for one hypothetical asset, with explicit recovery
bands; they are not freely selectable electrical bids or measured delivery.
The original six exact-service cap results and all earlier studies remain intact.

The next [finite causal policy](successors/finite-thermal-policy-v1/README.md)
separates numerical execution support from strict recovery and audits literal
rational-command endpoints. Its [preparation record](docs/results/2026/11-17/finite-thermal-policy-v1-preparation.md)
retains authored software checks and a 192-quarter footprint fixture; the
576-slot registered capture remains pending storage reserve. No new source-case
delivery count or energy comparison is available from that prepared stage.

The separate [rational recovery study](successors/rational-recovery-v1/README.md)
derives why exact terminal recovery forces an exact hold for finite rational
held commands and durations in this RC model. Its [complete findings](docs/results/2026/11-19/rational-recovery-findings.md)
retain 144 roles: 11 exact holds, 22 rational-class obstructions, 105 positive-band
roles not classified and six unavailable parent caps. Independent reconstruction
and four exact phase replays pass. This is not the pending policy execution,
physical validation or energy savings; original real-control certificates remain.

Current publication and proof limits: [release status](docs/release-status.json).
Integrated in [PR #1](https://github.com/alvarovillalbaa/demand-flexibility/pull/1).

```sh
PYTHONPATH=src python3.12 -m demand_flexibility demo
PYTHONPATH=src python3.12 -m unittest discover -s tests/unit
PYTHONPATH=src python3.12 scripts/verify.py
```

Start with the [source specification](docs/provenance/EN-05-demand-flexibility.md),
[model and accounting boundary](docs/references/model.md),
[commands](docs/references/commands.md), and [thesis](reports/thesis.md).
The public JSON interfaces are `estimate`, `compose`, `schedule` and `verify`.
All assets, participation, weather and event-days are invented T2 fixtures.
Simulation results establish behavior of the declared model only.

An isolated [complete-analysis successor](docs/references/complete-analysis-v1.md)
now requires the exact registered experiment matrix and consistent paired
baseline/service evidence before H1 inference. It preserves the intact study's
mean, interval and acceptance while rejecting missing, duplicate or contradictory
outcomes. Original source, ledgers and frozen studies remain unchanged.

The delivery includes thermal demand, interruptible/noninterruptible jobs and
charging obligations. Charging is owned exclusively by this SDK in its exports;
a consumer must reject another export of the same physical control variable.
The main study retains 1920 runs on 60 event-days. It demonstrates load shifting
in its invented model; total-horizon energy is conserved, and late departures
can still prevent service completion. Correlation-aware calibration remains
inconclusive under the declared paired uncertainty test.
No real customer control, market qualification or capacity guarantee is implied.
No code redistribution license is assigned.

[References](REFERENCES.md) · [Sources](SOURCES.md) · [Evidence limits](GAPS.md)
