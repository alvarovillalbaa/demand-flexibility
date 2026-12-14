# Continuous retention for the chronological EV guard

The [parent guard](../ev-thermal-guard-v1/README.md) compares the
recorded and rescheduled thermal proxies at seven hourly retentions.
This successor checks the whole closed interval under a retention
that is fixed across each complete run.

Every stored counterexample gives an exact retention and run-opening
state. Passing days have a closing sign proof and a daily peak
certificate over all openings. The repair shrinks the parent selected
partial schedules along their original directions.

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run_retention.py replay --freeze-sha256 <pin-from-verification>
python3.12 -B audit_retention.py --freeze-sha256 <pin-from-verification>
```

[Protocol](protocol.json) · [Findings](../../docs/results/2026/11-26/ev-thermal-retention-findings.md) · [Verification](../../docs/results/2026/11-26/ev-thermal-retention-verification.json)
