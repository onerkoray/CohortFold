# Validation report — v0.3.0-preview.1

Checkpoint 2026-12-26; Linux x86_64, Rust 1.85.1, PyArrow 25.0.1. Phase 2 historical results retained in VALIDATION-PHASE2.md.

| Check | Result |
| --- | --- |
| Rust offline locked workspace tests | PASS, 92 tests |
| Phase 3 Python tests | PASS, 24 tests (21 integration suite + 3 added focused tests) |
| Rust Clippy all targets, warnings denied; formatting | PASS |
| Offline release build | PASS |
| Independent Phase 1 plan oracle and Phase 2 scan golden | PASS |
| Release report JSON Schema and separate byte-identical demo replay | PASS |
| Core/detect/ingest WASM cross-compile | PASS, no runtime parity claim |
| All four Parquet/IPC file directions | PASS |
| Composite, cyclic, fully null and partial null keys | PASS |
| Invalid schema, duplicate PK, orphan FK, bucket overflow | PASS (rejected) |
| Tampered output, manifest, wrong key, extra output, unsafe key permissions | PASS (rejected) |
| Independent SQL JOIN count and total | PASS (4 rows, total 800 in both source and output) |
| External review, malicious native decoder fuzzing, advisory scan | NOT RUN |
| Real-data utility/re-identification, deployment, Windows/macOS execution | NOT RUN |

Tests use synthetic inputs. No actual personal records or credentials. See RELEASE-V1.md and PHASE3-EVALUATION.md for exact methodology and limitations.

## End-to-end performance (exploratory)

| Input → output | Records | Transform + verification seconds | Separate replay seconds | Peak RSS MiB (transform) | Rows/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| parquet → arrow | 110,000 | 18.40 | 13.34 | 112.61 | 5,977 |
| arrow → parquet | 110,000 | 10.96 | 11.97 | 112.05 | 10,036 |

Large scale: 100,000 customers + 1,000,000 orders, Parquet → Arrow, successfully committed after embedded independent row/relationship replay. Both source and output file hashes were independently recomputed. The second timed standalone replay was stopped before completion, so no large-scale wall/RSS result is reported. See large-release-check.json. Arrow → Parquet at 1.1m was not run. Small benchmark results are single observations with concurrent workload; not an unbiased speed comparison.
