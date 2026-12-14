# EN-05 bounded-error forcing reports

This successor uses the same asset, forcing rectangles, event caps, heat quanta, service constraints and state-feedback errors as [partial forcing](../partial-forcing-v1/README.md). In quarters originally committed before the forcing was known, it replaces one exact current signal with a report with bounded absolute error. The other forcing component remains hidden. The [protocol](protocol.json) fixes two ratios of report error to signal halfwidth. The [reference](reference.md) derives the predecessor and the recovery bound.

The [local freeze](freeze.json) covers source, protocol and controls entered before the first complete noisy-report matrix. Past exact and hidden-endpoint outcomes were already available. The [first study](results/study.json) records every source role. The [independent audit](results/audit.json) matches each complete interval-series digest and verdict with a direct posterior-window calculation. The audit and the primary calculation share source parsing, role orchestration and evidence encoding.

This study uses synthetic forcing and authored error bounds for one hypothetical asset. Its numerical results concern policy certification under the registered model. It contains no measured equipment or operating approval.
