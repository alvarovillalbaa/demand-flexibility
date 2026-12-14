# Last feasible intervention time for workplace EV charging

With ten minutes restored at the modeled deadlines, a recovery cut
**before 11:06:06** reaches all 11 originally feasible days missed by
the event-aware controller. A cut exactly at 11:06:06 misses at least
one day. The same limit holds for the six missed days under the
selected-reserve controller, for 15-minute restoration, and at every
tested feeder rating, including unlimited aggregate power. The first
unmet shortened deadline closes that window under the registered rule.
[Workplace charging data](https://doi.org/10.7910/DVN/NFPQLW) ·
[Earlier recovery tests at two fixed times](workplace-ev-deadline-rescue-findings.md)

Allowing a session to resume inside its restored window after the
shortened deadline separates the effect of that rule from the
remaining physical constraints in the model. The revised last cuts
are inclusive. Clock times in the table are rounded to milliseconds.

| Executed schedule | Restored time | Cut that reaches the whole cohort under the original rule | Last cut with the restored window governing expiry |
| --- | ---: | --- | --- |
| Event-aware, 11 days | 10 minutes | Before 11:06:06 | 11:07:39.655 |
| Event-aware, 11 days | 15 minutes | Before 11:06:06 | 11:12:39.655 |
| Selected reserve, 6 days | 10 minutes | Before 11:06:06 | 11:09:02.395 |
| Selected reserve, 6 days | 15 minutes | Before 11:06:06 | 11:14:02.395 |

Each last cut is identical under the inherited, +25%, +50%, and
unlimited feeder cases in its row. The individual 6.6 kW charging
limit and remaining connected time still restrict recovery. The
original and restored-window results agree at the two previously
tested intervention times and across all 16 resource pairs.
[Original-policy timing aggregates](../../../../successors/workplace-ev-rescue-clock-v1/results/study.json) ·
[Restored-window timing aggregates](../../../../successors/workplace-ev-rescue-clock-v1.1/results/study.json)

At the inherited feeder limit and with the full 15 minutes restored,
waiting for the inferred arrived-request warning still loses two
event-aware days, even with the relaxed expiry rule. Their warnings
occur **38 min 44.931 s** and **85 min 34.838 s** after their latest
feasible recovery cuts. With 25% additional feeder power and ten
minutes restored, every missed day in both cohorts can recover at
its own warning. These warning times vary by day. The table instead
asks for one fixed intervention time that covers a whole cohort.

The solvers replayed all 398 scored site-days and retained only
aggregates. The independent audit checked all 272 resource clocks
per study, with exact attaining flows and strict affine cut proofs.
Both studies replay byte for byte using the same pinned archive.
They describe retrospective, ideally interruptible charging with
full-roster information at the intervention. Actual request
visibility, continued connection and field recovery remain open.
[Verification](workplace-ev-rescue-clock-verification.json)

## Reproduce from the owner repository

Use the [published source and file hashes](../../../../successors/workplace-ev-notice-v1/source.json)
to obtain a temporary byte-exact original CSV. Set `workplace_csv` to
its path before running the verifier.

```sh
python3.12 -B tools/verify_rescue_clock_export.py --csv "$workplace_csv" \
  --replay-python "$(command -v python3.11)" \
  --freeze-sha256 200646aa39123a78e17c95f6554a2d8c2dfb48f38f7bb32b32cf060b6dc91bf8 \
  --study-sha256 6f26cd9e6c7c92218b2aedcc8ebd410d87769ac8c900baf6087011721fdc9e5f
```

Add `--restored-freeze-sha256
6f1e0a42d229fde6adacb309347ccb510ad5da53fea3df52dd4d8257025b7e66`
and `--restored-study-sha256
4e5a865e1a4d3d954942ba8c91dbc8d27448db40b8c86f9c6abba56166252737`
to reproduce and audit the restored-window case.
