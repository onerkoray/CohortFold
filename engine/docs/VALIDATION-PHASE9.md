# Local validation · Phase 9 · 0.9.0-preview.1

Linux x86_64, 2026-12-26. Rust 1.85.1, CPython 3.12.16, PyArrow 25.0.1,
Node 24.24.0, Chromium 151.0.7922.34. Synthetic data only. Local CI
commands were run where listed. No hosted CI, publication or external audit.

| Suite | Result |
|---|---|
| History engine, oracle cohorts, replay and consistency checks | 49/49 |
| Offline Chromium history checks | 26/26 |
| Exact Python and JS scenario comparisons | 5/5, 17 releases and 23 pairs |
| Explicit small-panel oracle | 200 panels, 803 releases, 1,420 pairs |
| Explicit interval oracle | 200 pairs |
| Deterministic sensitivity grid | 480 scenarios |
| Rust workspace, format and Clippy | 97/97, format and Clippy passed |
| Python release, analysis and evidence | 102/102 |
| Portable native/WASM | 115/115 and 15 timed output pairs |
| Node Worker | 29/29 |
| Studio units and native Pareto | 58/58 and 24/24 |
| Studio Chromium regression | 64/64 |
| Vault native, independent Node and Chromium | 87/87, 9/9 and 42/42 |
| CLI goldens, scan, privacy benchmark and Merkle benchmark | Passed |

The scenarios, oracle panels and sensitivity grid are included within
the functional checks. Counts are not additive evidence of independence.
The Chromium suite used a container without its OS sandbox. Application
network checks saw file and blob requests only. Firefox/Safari untested.

## Default synthetic retail panel

Each wave has 120 customers with 108 present in all four. This table uses
the latter denominator for both risk columns. Loss uses the entire wave.

| Wave | Single mean | Prefix mean | Prefix k | Below 5 | Only after composition | Loss |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 5.56% | 5.56% | 8 | 0 | 0 | 32.09% |
| 2 | 7.41% | 12.04% | 2 | 14 | 10 | 23.59% |
| 3 | 5.56% | 18.52% | 1 | 29 | 23 | 33.28% |
| 4 | 9.26% | 27.78% | 1 | 49 | 41 | 29.43% |

The final historical mean is 30/108. Three members are singletons. Forty-one
members met k=5 in each separate fixed-cohort release yet fell below it
when trajectories were combined. No assertion about actual identity is made.
Waves 3 and 4 have no equal QI labels. At six units of permitted change the
interval rule covers all 116 true links within 7,464 candidates. Precision
is 1.55% and no mutually unique candidate is correct. The two diagnostics
have different assumptions. The first-policy counterfactual gives a final
loss of 32.29%, versus actual 29.43%. Relative to wave one, the data
contrast is +0.20 pp and policy contrast −2.86 pp, net −2.66 pp.

## Runtime observations

Medians of three in-memory four-wave summaries were 36.04 ms for 1,000,
162.84 ms for 10,000 and 1,012.02 ms for 50,000 modeled units per wave.
These are component timings. See [protocol](PHASE9-EVALUATION.md) and
[operator guide](HISTORY-V1.md) for limits and interpretation.

[History checks](../benchmarks/history-evaluation.json) ·
[Browser](../benchmarks/history-browser.json) ·
[Studio](../benchmarks/history-studio-regression.json) ·
[Vault](../benchmarks/history-vault-regression.json) ·
[Portable](../benchmarks/history-portable-regression.json)
