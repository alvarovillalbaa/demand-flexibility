# EN-05 sensor error and heat-command resolution

Nine synthetic thermal-policy cases have a stricter sensor-error ceiling
once the controller's heat commands are discrete. The existing
successor-temperature spread condition permits errors up to about
99.9967% of the source signal halfwidth in those cases. A command
quantum of 0.1 kW lowers the necessary ceiling to 74.9967%. The ceiling
applies even with perfect indoor-state feedback and unlimited electrical
power. The cases use the mild, cold and warm rectangular forcing
profiles with a ±0.0199 K recovery band and the 13 kW comparison cap.
[Analytical derivation](../../../../successors/forcing-lattice-obstruction-v1/README.md) ·
[Exact directed bounds](../../../../successors/forcing-lattice-obstruction-v1/results/analysis.json)

| Useful-heat command quantum (kW) | Cases | Necessary error ceiling (% of signal halfwidth) | Outdoor error ceiling (K) | Internal-gain error ceiling (kW) |
| ---: | ---: | ---: | ---: | ---: |
| 0.001 | 3 | 99.7467 | 0.997467 | 0.199493 |
| 0.01 | 3 | 97.4967 | 0.974967 | 0.194993 |
| 0.1 | 3 | 74.9967 | 0.749967 | 0.149993 |

The columns describe alternative sensors. The outdoor and internal-gain
halfwidths are 1 K and 0.2 kW. Each has the same full heat-equivalent
span of 0.4 kW. When the recovery band is narrower than the full
uncertain successor-temperature span, the continuum of report windows
requires overlap between adjacent command intervals. The ratio ceiling
decreases by the command quantum divided by 0.4 kW. Both recovery
checkpoints yield the same ceiling for these nine cases. The other
sixteen added cases fall outside this strict-width argument.
[Source bounded-report study](../11-24/noisy-forcing-findings.md)

## Full-horizon bounds

All 25 cases received a certified endpoint and an ideal-feedback refusal
endpoint for each of the two signal channels and each state decoder.
The same brackets and node-series digests occur for both channels in
these profiles. The table gives the least and most tolerant cases within
each cap cohort. Each interval runs from a certified ratio to the ratio
where the ideal policy has already been excluded. Values are percentages
of signal halfwidth rounded for display.

| Electrical cap | Indoor-state decoder error (K) | Cases | Least tolerant case | Most tolerant case |
| --- | ---: | ---: | ---: | ---: |
| Original event cap | 0 | 10 | 76.0010–76.0132% | 98.5474–98.5596% |
| Original event cap | 2⁻²⁰ | 10 | 75.9888–76.0132% | 98.4863–98.5596% |
| 13 kW comparison | 0 | 15 | 74.9878–75.0000% | 99.7437–99.7559% |
| 13 kW comparison | 2⁻²⁰ | 15 | 74.9756–75.0000% | 99.7314–99.7559% |

The analytical lattice ceiling lies inside all 36 numerical brackets for
the nine narrow-band cases. Applying it to the least tolerant case under
the bounded state decoder gives a combined interval from about 74.9756%
to 74.9967%. With the exact decoder all 50 brackets span a single grid
step of 1/8192 of the signal halfwidth. With the bounded decoder, 44 of
the 50 brackets span more than one step. The widest is 9/8192 of the
halfwidth, about 0.110 percentage points. Exact feasibility inside those
intervals and at the continuous thresholds remains open.
[Per-case results](../../../../successors/forcing-threshold-v1/results/study.json) ·
[Grouped bounds](forcing-threshold-analysis.json)

The first serial calculation reached its 600-second limit before writing
a scientific result. The parallel evaluation preserved that attempt and
used the same frozen cases and predecessor kernels. Independent numerical
implementations agreed on all 1,032 probes and 3,096 node-series digests
on Python 3.11. The analytical checkpoint result replayed on Python
3.11 and 3.12. The bounds apply to the synthetic forcing, actuator and
service assumptions only. Field calibration and operating authority
remain open.
[Serial attempt](forcing-threshold-serial-timeout.json) ·
[Independent audit](../../../../successors/forcing-threshold-v1/results/audit.json) ·
[Verification](forcing-threshold-verification.json)
