# Protocol history and pilot decisions

Last updated: 2026-11-04

Pilot v1 retains its frozen source archive, 288 original outcomes and analysis.
Its rule controller held thermal energy at the lower bound after activation and
attempted recovery only at the final interval. The gate rejected that thermal
proposal and substituted the reference. Before main freeze, the rule was
changed to resume its local thermostat/job/charging policy immediately after
the event, from the actual state. This is pilot-driven controller development;
pilot results are not confirmation of the corrected rule. Replay of pilot v1
uses its archived source, not the corrected implementation.

The original candidate sample size was 36 days. Pilot paired standard deviation
was 0.24686 in peak-reduction fraction, implying approximately 48 days for an
80% normal-approximation sensitivity to a 0.10 effect. Main fixes 60 distinct
event-days: 20 per regime, 24 standard-mix and 36 held-out-mix days. Approximate
80% sensitivity is 0.0892; the actual decision uses the preregistered bootstrap
lower bound and service requirements. These are simulation-distribution
quantities, not a power guarantee for measured buildings.

All source changes precede the main freeze. Any further outcome-dependent change
requires a new version, a new freeze, and retention of the superseded outcomes.
