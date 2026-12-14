# Charging from the clock or past meter readings

The earlier CoSSMic study computes a hindsight minimum evening peak
with equal charging energy and a two-hour window extension. This
experiment replays chronological schedules under the same conditions.
It compares uniform charging, a rule that prefers hours outside the
event, and two receding schedules. One projects the last completed
hour's household background. The other uses the hourly profile from
the latest earlier complete day.
[Protocol](protocol.json) ·
[Earlier study](../metered-ev-shift-v1/README.md) ·
[Source release](https://data.open-power-system-data.org/household_data/2020-04-15)

Each rule receives the adopted session energy, limit and deadline
at its release. The meter provides hourly energy for retrospective
scoring. The study treats these session cards as modeled inputs.

Replay from this directory with Python 3.11 or 3.12. The pinned
archive remains in its owning `energy-orchestration` checkout.

```sh
python3 -B run.py replay --freeze-sha256 "$(shasum -a 256 freeze.json | cut -d ' ' -f 1)"
```
