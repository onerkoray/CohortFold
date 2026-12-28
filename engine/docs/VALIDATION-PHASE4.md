# Validation report — Phase 4 / 0.4.0-preview.1
2026-12-26. Linux x86_64, PyArrow 25.0.1. Rust core remains at tested Phase 3 version 0.3.0-preview.1; the current environment has its existing executable but no Rust compiler. No Rust-source changes. Rust 92 tests are prior Phase 3 results, not counted as rerun here. See VALIDATION-PHASE3.md and VALIDATION-PHASE2.md.

| Gate | Result |
| --- | --- |
| Phase 3 Python integration suite | PASS, 24 rerun |
| Phase 4 analysis suite | PASS, 30 (28 in combined suite + 2 focused resource/PK checks) |
| Rust tree against previous verified SHA manifest | PASS, byte identical |
| Phase 1 plan and Phase 2 scan golden via existing planner | PASS |
| Analysis spec and both report modes JSON Schema draft 2020-12 | PASS |
| Candidate exact Pareto audit (separate code, no engine imports) | PASS, 48 candidates; all constraints and exact fronts match |
| Independently computed categorical TV / ordered W1 / signed loss | PASS, synthetic golden and randomized examples |
| Independent SQLite grouped join | PASS |
| Manifest tamper, unknown, infeasible, key and resource bounds | PASS |
| Fresh Rust compile/test, external security audit, population inference | NOT RUN |

## Synthetic experiment results

| Customers | Orders | Seed | Candidates | Feasible | Frontier | Time (s) | Peak RSS MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2,000 | 4,000 | 101 | 12 | 6 | 4 | 2.891 | 100.58 |
| 2,000 | 4,000 | 202 | 12 | 5 | 4 | 2.553 | 100.60 |
| 2,000 | 4,000 | 303 | 12 | 6 | 4 | 2.685 | 101.35 |
| 10,000 | 20,000 | 101 | 12 | 12 | 11 | 9.114 | 129.40 |

All 48 candidates have independently verified objective vectors/constraint states and frontier membership; the repeated timing trial gave identical feasible counts and exact frontier IDs. 960,000 conditional guesses: all 48 descriptive Wilson intervals contained the exact model expectation. This is not evidence of real-world reidentification probabilities. The 30,000-record experiment processed 360,000 candidate-record visits before separate metric passes. No user records, no publication.
