# EN-05 forcing reports with bounded measurement error

Both outdoor-temperature and internal-gain reports retain all **25 added policy certificates** up to half of the original signal halfwidth. Ten use the original event cap and fifteen use the 13 kW comparison. For each tested channel, error ratio and state decoder, the full ledger contains 305 certified policies, 247 ideal lattice obstructions and 24 unavailable original-cap roles. The count before introducing any forcing report is 280 certified policies. [Exact-report comparison](partial-forcing-findings.md) · [Matched study](../../../../successors/noisy-forcing-v1/results/study.json)

| Maximum outdoor report error (K) | Maximum internal-gain report error (kW) | Retained at original cap | Retained at 13 kW |
| ---: | ---: | ---: | ---: |
| 0.25 | 0.05 | 10/10 | 15/15 |
| 0.50 | 0.10 | 10/10 | 15/15 |

The two error columns describe alternative sensors. Each report controls only its own uncertainty. The full hidden signal interval remains in the policy calculation. Bounded error is adversarial within the stated range and can vary by quarter. The results apply to the existing exact and 2⁻²⁰ K indoor-state decoder variants. The same roles are certified at both levels and with an exact report. Feasibility shrinks as the error grows, so the endpoint results certify those roles for all smaller errors as well. The channel-specific digests of the computed interval series agree at the two tested levels. The model permits strict outdoor-channel advantages on other inputs through the temperature dependence of the electrical cap. [Derivation and scope](../../../../successors/noisy-forcing-v1/reference.md)

| Useful-heat command quantum (kW) | Retained at original cap | Retained at 13 kW |
| ---: | ---: | ---: |
| 0.001 | 4 | 3 |
| 0.01 | 5 | 6 |
| 0.1 | 1 | 6 |
| 1 | 0 | 0 |

At a committed uncertain quarter immediately preceding a recovery checkpoint, a halfwidth of at least 0.009950 K is necessary under an exact single-signal report. The corresponding floor rises to approximately 0.012438 K at one-quarter signal halfwidth error, 0.014925 K at one-half, and 0.0199003 K at full halfwidth error. For the nine retained roles with a 0.0199 K recovery band, both receiving quarters have the full synthetic forcing intervals. The one-step bound therefore rules out these roles above a fractional error of approximately 0.99996658. Their maximum tolerable error within the remaining range is open. At full halfwidth error, a report can cover the entire prior forcing range, so the information advantage disappears for every role. [Exact recovery bounds and role identities](noisy-forcing-analysis.json)

The 576 source roles include 132 roles with recomputed intervals at both error levels, 288 with identical information, 132 inherited exact-recovery obstructions and 24 unavailable caps. The complete study contains 4,608 verdicts. The independent audit matched all 305,712 computed interval sets by their node-series digests and also matched the verdicts. The two implementations share source parsing, loop structure and evidence encoding. The first development run exposed three fixture expectation errors. Its failure was retained, and the corrected controls passed in both runtimes before the full matrix was frozen and evaluated. [First development receipt](noisy-forcing-development.json) · [Passing development receipt](noisy-forcing-development-02.json) · [Independent audit](../../../../successors/noisy-forcing-v1/results/audit.json) · [Verification](noisy-forcing-verification.json)

The asset, forcing, signal accuracy bounds and heat lattice are hypothetical. This source-workspace evidence does not establish a field calibration, actual energy savings, suitability for customer admission or authority to operate equipment. The numerical results above half the source halfwidth still require a successor study.
