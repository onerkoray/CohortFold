# Local validation · Phase 8 · 0.8.0-preview.1

2026-12-26. Linux x86_64 shared runner, Rust 1.85.1, CPython 3.12.16,
cryptography 50.0.0, PyArrow 25.0.1, Node 24.24.0 and Chromium 151.0.7922.34.
Synthetic inputs only. These checks concern functional correctness, negative
controls and interoperability. No independent external security review.

| Suite | Local result |
|---|---|
| Native vault, cryptographic controls, Arrow/Parquet and CLI | 87/87 passed |
| Chromium vault including browser/native exchange and 30-second timeout | 42/42 passed |
| Independent Node envelope and keyed mapping checks | 9/9 passed, 20,000 entries recomputed |
| Rust workspace including 3 framed input tests | 97/97 passed |
| Rust formatting and Clippy all targets | Passed |
| Python release, analysis and evidence regression | 102/102 passed |
| Original Studio Chromium suite on the Phase 8 HTML | 64/64 passed |
| Studio unit checks and synthetic native Pareto matches | 58/58 and 24/24 passed |
| Native/WASM semantic matches and additional timed comparisons | 115/115 and 15/15 passed |
| Portable Node Worker | 29/29 passed |
| Planner and scan goldens, privacy benchmark and Merkle replay | Passed |

[Native trials](../benchmarks/vault-native-results.json) ·
[Chromium](../benchmarks/vault-browser-results.json) ·
[Independent reader](../benchmarks/vault-independent-results.json) ·
[Studio regression](../benchmarks/vault-studio-regression.json) ·
[Portable regression](../benchmarks/vault-portable-regression.json).

## Envelope microbenchmark

| Raw payload | Median seal, ms | Median open, ms | Pairs |
|---|---:|---:|---:|
| 1 KiB | 218.88 | 211.78 | 5 |
| 1 MiB | 189.78 | 166.99 | 5 |
| 4 MiB | 171.98 | 180.27 | 5 |

All 15 byte comparisons matched. Timing variance on this shared machine is
large relative to differences between sizes. These are binary primitives
including the KDF, excluding complete CLI, JSON and browser operation costs.
See the [evaluation protocol](PHASE8-EVALUATION.md) for limitations and
[operator guide](VAULT-V1.md) for trust requirements.

The Rust CLI gains plan-stdin. The planning semantics and Phase 6 WASM are
unchanged. SHA-256 of zeroleak_wasm.wasm remains
5697cc7377ec5d7e77c253a41d77c42218ad1e9fcac6b5287b98be4bf0832bb1.
Studio is self-contained and uses the browser's WebCrypto implementation.
The native package requires a rebuilt CLI for vault operations. Remote CI
has not been run. No publication, real customer data, Windows ACL validation,
Firefox/Safari approval, secure erase or external audit is claimed.
