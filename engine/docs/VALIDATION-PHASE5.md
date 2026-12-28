# Validation report — Phase 5 / 0.5.0-preview.1

2026-12-26. Linux x86_64, CPython 3.12, cryptography 50.0.0, PyArrow 25.0.1, Node.js 24 and OpenSSL CLI. Previous Rust/release v0.3.0 and analysis v0.4.0 source layers unchanged (32 files checked against preceding SHA256SUMS). Rust compiler not present; Rust 92 tests are historical Phase 3, not rerun.

| Check | Result |
| --- | --- |
| Full Python integration suite | PASS 102 (24 release + 30 analysis + 48 evidence) |
| RFC 8032 published Ed25519 vector | PASS |
| Streaming vs recursive roots | PASS, 258 tree sizes |
| Exhaustive small inclusion paths | PASS, 1,225 positive + 1,225 changed-chunk checks |
| Signature, nonce, scope, ID, proof, file and manifest mutations | PASS (rejected) |
| Omitted contract table, validly signed false report | PASS (coverage and semantic replay reject respectively) |
| Python/Node public, whole private and private chunk cross-language checks | PASS |
| OpenSSL CLI independent signature check | PASS |
| Dependency-free Node public golden vector and Python parity | PASS |
| Actual 300 / 6,000 record release and analysis evidence | PASS |
| Public/private/proof JSON Schema draft 2020-12 | PASS |
| Phase 1/2 golden and Phase 4 independent benchmark audit | PASS |
| External security audit, OS sandbox proof, fresh Rust compilation, current advisory scan, Windows/macOS execution | NOT RUN |

## Byte-tree performance

File sizes include 7-byte partial final block. Three trials per mode. Times include fresh subprocess setup; max RSS is the recorded process watermark, not a total OS guarantee.

| Size MiB + 7 bytes | Chunks | Producer median seconds | Independent verifier median seconds | Producer MiB/s | Verifier MiB/s | First/last proof sibling count |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 2 | 0.093 | 0.094 | 10.78 | 10.63 | 1 / 1 |
| 64 | 65 | 0.300 | 0.321 | 213.40 | 199.55 | 7 / 1 |
| 512 | 513 | 2.000 | 1.861 | 256.02 | 275.14 | 10 / 1 |

Independent benchmark audit regenerated all three roots, verified six path depths and 18 hashing timing trials.

## Real synthetic release evidence (one trial per size)

| Records | Create + replay s | Public verify s | Private file verify s | Semantic replay s | Public envelope bytes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 300 | 1.248 | 0.091 | 0.113 | 1.102 | 555 |
| 6,000 | 2.520 | 0.325 | 0.104 | 1.845 | 555 |

Ed25519 microbenchmark: 1,000 operations each; 16099 sign/s and 3235 verify/s. Timing is exploratory; concurrent workloads, cache, runtime startup and parent process RSS watermark can affect observations. No real keys or data distributed.
