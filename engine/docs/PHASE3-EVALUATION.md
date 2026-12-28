# Phase 3 evaluation protocol

## Questions and hypotheses

- H1: converting between Apache Arrow IPC file and Parquet preserves exact retained logical values and declared PK/FK tuple relations, including compound keys and cycles, when transforms are compatible.
- H2: an independently implemented replay oracle detects incorrect values, stale policies, missing rows, altered manifests, and invalid source/output relations rather than accepting a producer's claim.
- H3: batch-based transformation avoids retaining entire tables; disk-backed relationship verification trades storage and random index access for lower working memory. RSS may still vary because of native allocators and Arrow decoding.

## Controlled synthetic workload

Two tables (customers and orders), deterministic customer membership, 10:1 order-to-customer ratio, reserved example.test domain, no true personal records or credentials. Key is fixed only in the private synthetic benchmark; test keys are never recommended for real data.

Reference benchmark creates input outside the timed region, runs a new transform process (includes input SHA-256, complete written output, independent replay, keyed SQLite source/output PK/FK checks, output hashes, manifest and staged directory rename), then a separate verify process. The process must report exact expected row counts and identical reports. Linux wait4 measures wall time, CPU time and peak process RSS separately. Keep raw results; no cache flush or dedicated hardware. One trial per scenario, concurrent test workloads may overlap, not a production throughput guarantee or fair format comparison. Larger confirmatory experiments should use randomized order, independent repeated runs, diverse data distributions, cache regimes, multi-column keys, many-table topologies, pathological high cardinality and disk-quota instrumentation. Benchmark script accepts both formats and 100k–1m orders; report only completed scenarios.

The test suite also includes a separate SQLite foreign-key schema and direct SQL JOIN count/SUM comparison on synthetic actual input/output; source relations are tested independently of producer tokens. This is not a full benchmark of analytical utility (Phase 4). Oracle diversity is at application level; format engine and runtime are shared.

## Standards and reference documents

- Apache Arrow columnar and IPC file format: https://arrow.apache.org/docs/format/Columnar.html
- Apache Parquet page checksum documentation: https://parquet.apache.org/docs/file-format/data-pages/checksumming/
- Version-specific PyArrow ParquetFile API: https://arrow.apache.org/docs/25.0/python/generated/pyarrow.parquet.ParquetFile.html
- HMAC construction: https://www.rfc-editor.org/rfc/rfc2104
- SQLite foreign key semantics: https://sqlite.org/foreignkeys.html (the adapter explicitly implements MATCH FULL; SQLite's ordinary FK constraint differs for partial null keys).

These references describe format/cryptographic building blocks, not certification of ZeroLeak. No claim of statistical superiority, formal verification or actual anonymity. Independent external validation, software advisory review, cryptographic review and malicious compressed-data fuzzing remain required.
