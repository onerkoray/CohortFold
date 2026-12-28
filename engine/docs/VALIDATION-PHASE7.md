# Validation report — Phase 7 / 0.7.0-preview.1

2026-12-26, Linux x86_64 shared runner. Rust 1.85.1, Node 24.24.0,
CPython 3.12.16, Chromium 151.0.7922.34, Playwright 1.62.0, PyArrow 25.0.1.
Actual native reference and release WASM; no mocked planner or proof verifier.
Phase 6 checkpoint comparison: all 108 prior core, portable and distribution
files byte-identical. Existing protocol versions are preserved.

## Acceptance record

| Check | Current local result |
| --- | --- |
| Rust workspace tests and formatting/Clippy | PASS 94/94, format and Clippy |
| Python release, analysis, evidence regression | PASS 102/102 |
| Native/WASM structural JSON equality, rerun | PASS 115/115 (67 accepted, 48 rejected) |
| Native/WASM timing-pair output equality, rerun | PASS 15/15 |
| WASM ABI, module and worker protocol | PASS 11/11, 2/2, 8/8 |
| Actual Node worker-thread integration | PASS 29/29 (20 negative crypto cases included) |
| Studio graph, constraints, arithmetic, report mutations | PASS 58/58 |
| Independent generator equivalence | PASS 4/4 cohorts |
| Native vs Studio exact candidates | PASS 24/24 across 4 cohorts |
| Independent native report inspection | PASS 4/4 |
| Chromium end-to-end Studio integration | PASS 64/64 |
| Chromium no-egress controls, included above | PASS: offline file/blob only; same-origin online fetch/XHR/importScripts blocked |
| Studio import/export, real WASM plan and scan, Ed25519/Merkle tests | PASS (included in 64) |
| Six views at mobile viewport, keyboard graph and light theme | PASS (included in 64) |
| Repeat Studio HTML assembly | PASS exact bytes for both HTML files and build metadata |

Raw result files: [unit](../benchmarks/studio-unit-results.json),
[parity](../benchmarks/studio-parity-results.json),
[browser](../benchmarks/studio-browser-results.json),
[portable regression](../benchmarks/studio-portable-regression-results.json),
[portable Worker regression](../benchmarks/studio-portable-worker-regression-results.json).
The earlier Phase 6 Chromium 41 checks are historical; see
[Phase 6 validation](VALIDATION-PHASE6.md). CI workflow supplied but not
run on GitHub or published.

## Synthetic reference experiment

The exact candidate grid uses deterministic generated customer ages and
linked orders, one age quasi-identifier, four declared workload queries
and weighted relative query losses. Three minimization objectives: mean
individual match-risk proxy, maximum match-risk proxy, weighted utility
loss. Four independent Python generated Parquet cohorts are replayed by
the Phase 4 native optimizer and matched against the Studio simulation.

| Cohort / constraint | Rows | Candidates | Feasible | Nondominated |
| --- | ---: | ---: | ---: | ---: |
| Balanced default | 560 | 6 | 2 | 2 |
| Clustered | 840 | 6 | 3 | 3 |
| Sparse | 280 | 6 | 0 | 0 |
| Balanced, stringent k | 280 | 6 | 0 | 0 |

For the default seed 101, k≥5 and maximum utility loss 45%, both 15 and
30-year buckets are nondominated. Both have actual minimum k=24 and
maximum match risk 1/24. Exact mean match-risk proxy is 1/28 and 3/140
respectively; utility losses are 254332906/757251285 and
262735328/690971085. The objective values are not empirically estimated
attack probabilities or approval to release. All exact fractions in
the result and report inspector are compared without floating-point
dominance. Per-query displayed numeric comparisons use tolerance 1e-12.

A single maximum bounded synthetic run of 4,800 total rows and 16 candidates
completed in 51.41 ms in Node in the unit test. This is a host-specific
single timing, not a browser latency or general large-data performance
claim. Native times include real Arrow/Parquet transformation and replay
and are not comparable throughput measurements; no universal speedup
or p95 is asserted. See [evaluation](PHASE7-EVALUATION.md).

## Limitations and reproducibility

The browser uses a synthetic single-QI model, not a generic dataset
privacy analyzer. Arbitrary Arrow/Parquet execution, extended risk models,
signing and semantic replay are native services/CLI functionality.
Imported report inspection detects internal inconsistency, not forgery
of an entirely self-consistent report. No secure memory erasure, production
data, Firefox/Safari matrix, independent security audit, or accessibility
certification is claimed. Chromium's host sandbox was disabled in this
test runner; only application behavior and network policy were exercised.

Run the commands in README.md and consult STUDIO-V1.md to reproduce.
The homepage and Studio hashes are recorded in dist/studio/build-info.json;
the embedded Rust WASM SHA-256 remains
5697cc7377ec5d7e77c253a41d77c42218ad1e9fcac6b5287b98be4bf0832bb1.
Font licenses and dependency notices are included. SHA256SUMS inventories
are integrity checks, not publisher authentication.
