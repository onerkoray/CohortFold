# Validation report — v0.2.0-preview.1

Checkpoint: 2026-12-26. Linux x86_64, Rust 1.85.1 pinned baseline. Scope: metadata planner and bounded candidate scanner.

| Check | Result |
| --- | --- |
| Rust fmt | PASS |
| Workspace Clippy, all targets, warnings denied | PASS |
| Workspace offline locked tests | PASS: 92 total (34 core, 12 CLI, 24 detector, 22 ingest), 0 failures |
| Exhaustive short CSV framing corpus | PASS: 16,807 patterns inside one regression test |
| Release build, offline and locked | PASS |
| Phase 1 plan golden and independent hash/relation oracle | PASS |
| Phase 2 scan golden, output minimization, late row limit rejection | PASS |
| Draft 2020-12 shape schemas | PASS: 4 schemas, 4 fixture instances |
| wasm32-unknown-unknown core/detect/ingest cross-compile | PASS (compilation only) |
| Windows/macOS | NOT RUN; configured CI matrix |
| Browser execution, runtime network syscall trace, reproducible independent build | NOT VERIFIED |
| Third-party advisory scan, independent penetration test, real-data accuracy | NOT RUN |
| Actual data transformations and release approval | NOT IMPLEMENTED |

The Unicode email regex was revised after the first test exposed its excessive compiled size; a separate shape check bounds email length and structure. Tests then passed. CSV and JSONL malformed records, duplicate identifiers, irregular shapes, invalid UTF-8, resource budgets and output leakage are exercised. Static code design does not prove runtime no-egress; external OS isolation and independent audit still required.

See PHASE2-EVALUATION.md for methodology and the benchmark JSON artifacts for raw observations. Do not interpret the results as general real-data privacy recall or anonymity guarantees. No public GitHub repository or deployment is created.

## Final executable benchmark results

| Format | Rows | Bytes | Median seconds | Median MiB/s | Median rows/s | Max peak RSS KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| csv | 100,000 | 12,090,027 | 0.446 | 25.85 | 224,222 | 12,416 |
| csv | 1,000,000 | 120,900,027 | 4.591 | 25.12 | 217,841 | 12,416 |
| jsonl | 100,000 | 16,590,000 | 0.587 | 26.97 | 170,448 | 12,416 |
| jsonl | 1,000,000 | 165,900,000 | 4.660 | 33.95 | 214,580 | 12,416 |

Synthetic target decisions: 5600 TP, 20 FP, 0 FN, 5580 TN; micro precision 99.6441%, recall 100.0000%. Every false positive is a designed card-shaped hard negative (card task precision 90.91%). These are generator-specific observations, not real-world rates. Timing varies across trials; no general memory upper bound is inferred.
