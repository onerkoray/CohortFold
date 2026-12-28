# Phase 2 evaluation protocol

## Research question

Can a local scanner identify versioned syntactic candidates in structurally valid international tabular records while retaining bounded state, rejecting malformed inputs and not emitting raw values? This is an engineering feasibility study, not a clinical, compliance or anonymization evaluation.

Hypotheses:
- H1: a tenfold increase in rows at fixed field shape should not cause tenfold growth in peak retained memory.
- H2: strong evidence distinguishes generated valid/invalid profile variants; deliberately indistinguishable negatives expose semantic limits.
- H3: malformed inputs and exhausted logical resource budgets abort without partial output or raw diagnostic values.

## Reproduction

Rust 1.85.1, locked dependencies; Python 3 standard library. Linux is needed only for the wait4 peak RSS measurement.

```sh
cargo build --release --locked -p zeroleak-cli
python3 benchmarks/accuracy_benchmark.py
python3 benchmarks/stream_benchmark.py
```

Accuracy protocol: five deterministic random seeds, 200 positive and 200 negative examples per task, 28 tasks, 11,200 target-labeled examples. Python implements independent fixture generation/checksums. Test records are synthetic and not sourced from actual people; generated checksum-valid values are not guaranteed unassigned. No raw identifiers are persisted by the benchmark script. A strong pattern/format/checksum is a positive decision; context-only is review. Task labels intentionally distinguish syntactic resemblance from semantic target. Report includes TP/FP/FN/TN, precision, recall, F1 and descriptive Wilson 95% intervals. Generator families are correlated, not real-world independently sampled records. Other categories in each targeted run are not evaluated. No broad PII coverage, real-world recall, external baseline superiority or statistical generalization can be inferred.

Performance protocol: 100,000 and 1,000,000 rows per CSV/JSONL format, fixed four columns, one reserved .test email per record. Three cold subprocesses per scenario. File creation excluded; filesystem caches not flushed; initialization included. Process RSS measured via Linux wait4 ru_maxrss (KiB), not system-wide peak or guaranteed memory bound. Median wall time and throughput, all raw trial results and maximum RSS across trials retained. Verify row count, bytes and email count before accepting a trial. This measures sequential favorable structured workloads, not hostile maximum-width cells, storage I/O isolation or a production saturation benchmark.

Security protocol: type/format tests, chunk-boundary tests, Unicode cases, fail-closed late errors, byte/row/cell/column limits, 7^5 exhaustive short CSV framing patterns including invalid UTF-8, output canaries and deterministic golden report. Exhaustive here applies only to the stated five-byte alphabet, not general parser fuzzing. No formal verification, independent penetration test, OS sandbox proof, real-data evaluation or side-channel analysis.

Artifacts: benchmarks/accuracy-results.json, benchmarks/stream-results.json, scripts/verify_scan.py, docs/DETECTOR-PROFILE-v1.json, and crates/*/tests. JSON outputs are primary evidence; summaries are descriptive. Separate held-out, multilingual expert-labeled synthetic and licensed public datasets, baseline comparisons, full structured-format adapters and system-level fuzzing are subsequent milestones.
