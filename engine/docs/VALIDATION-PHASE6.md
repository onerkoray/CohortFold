# Validation report — Phase 6 / 0.6.0-preview.1

2026-12-26. Linux x86_64 shared runner (Intel Xeon Platinum 8370C), Rust
1.85.1, Node 24.24.0, CPython 3.12.16, Chromium 151.0.7922.34,
Playwright 1.62.0, PyArrow 25.0.1 and cryptography 50.0.0. Actual compiled
release WASM, no mock. Phase 5 implementation comparison: all 35 prior
Rust/release/analysis/evidence files byte-identical.

## Acceptance record

| Check | Local result |
| --- | --- |
| Rust workspace tests (previous 92 + 2 portable unit tests), rerun | PASS 94/94 |
| Python release, analysis and evidence tests, rerun | PASS 102/102 |
| Cargo format and Clippy all targets, locked | PASS |
| Native contract/scan golden checks | PASS |
| Prior privacy/Pareto and Merkle benchmark independent verification | PASS |
| Native/WASM structural JSON equality | PASS 115/115 (67 accepted, 48 rejected) |
| Native/WASM timing-pair output equality | PASS 15/15 |
| WASM import/export surface | PASS, zero host imports, narrow export set |
| WASM ABI/memory tests | PASS 11/11, exact 128 MiB maximum |
| Worker request rejection cases | PASS 8/8 |
| Node actual worker-thread integration | PASS 29/29, including 20 negative crypto checks |
| Real Chromium application/security integration | PASS 41/41 |
| Chromium file:// network disabled | PASS, observed only file/blob requests |
| Online same-origin network negative control | PASS, CSP blocked fetch/XHR/importScripts, no sentinel probe |
| Actual one-shot worker cancellation and 30-second timeout | PASS |
| Browser output canary / script injection | PASS |
| 100,000-row CSV scan inside Chromium Worker | PASS, 1048.9 ms worker compute |
| Source cache offline build and test | PASS with populated locked dependencies |
| Deterministic HTML from identical WASM and sources | PASS, exact bytes across repeat assembly |
| WASM absolute build path scan | PASS for workspace/Cargo-cache/home/Windows user prefixes |
| Dependency notice inventory | 27 locked registry crates + Rust upstream notices, included |

## Performance (milliseconds)

Each scale has five paired end-to-end measurements with alternating order.
Native includes temporary file writing and process start; WASM (Node) includes
compilation, instantiation and transfer into memory. Median of five,
all output values compared. See [evaluation](PHASE6-EVALUATION.md) for
definitions and raw JSON for dispersion. Shared runner and caches mean no
general speed claim.

| Rows | Bytes | Native median ms | WASM median ms |
| ---: | ---: | ---: | ---: |
| 1,000 | 43,688 | 21.31 | 30.96 |
| 10,000 | 456,698 | 79.15 | 64.44 |
| 100,000 | 4,766,798 | 408.65 | 359.24 |

Single 100,000-row Chromium job: 1048.9 ms
worker compute, 4,766,798 input bytes, independent of main-thread file read
and worker startup. Not directly comparable to Node medians.

## Reproducibility and limits

WASM binary: 1,617,135 bytes. SHA-256
`5697cc7377ec5d7e77c253a41d77c42218ad1e9fcac6b5287b98be4bf0832bb1`.
Standalone HTML: 2,902,885 bytes. SHA-256
`98fa0f16de3be0215ca51e02042d9059a0377aaf9e98b28527a168a48c0e92df`.

Raw results: benchmarks/portable-parity-results.json,
benchmarks/portable-worker-results.json,
benchmarks/portable-browser-results.json. Build fingerprints in dist/build-info.json.
No real personal data, signing keys, private data or browser binaries bundled.
Source/registry paths remapped in WASM build metadata. Deterministic HTML from
a fixed binary is not proof of independently reproducible cross-host binary
builds. Runtime accepts bounded Rust input; native Arrow/Parquet transformation,
analytic risk optimization and full semantic replay remain native-only.

Tested Chromium only; Firefox/Safari, multi-OS/architecture browser execution,
extended fuzzing and external audit remain release gates. The local headless
browser test runs with OS browser sandbox disabled due to runner restrictions:
CSP and Worker application isolation were tested, not the OS sandbox. Users
should not disable their browser sandbox. Browser/OS/extensions and package
provenance remain trusted; cleanup is not secure erase. A signature, candidate
scan or privacy metric does not establish anonymity or legal approval.

No GitHub repository, website, package, DOI or external deployment was published.
