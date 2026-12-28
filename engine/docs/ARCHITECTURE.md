# Architecture decisions

## Boundary diagram

```text
contract.json + policy.json
       |
       v
 CLI: regular-file + bounded read
       |
       v
 strict JSON -> typed model -> contract validation
       |                         |
       |                    private fingerprint
       v                         v
 exact schema binding -> policy compiler -> key equivalence components
       |
       v
 private, deterministic planned_not_executed JSON (stdout)
```

Implemented crates:
- zeroleak-core: model, strict_json, planner, no I/O. Typed APIs can be called without JSON; callers must respect memory limits before constructing models.
- zeroleak-cli: local regular-file adapter, JSON status on stdout/stderr, exit codes.

- zeroleak-ingest: generic BufRead adapter, bounded CSV state machine, strict flat JSONL/text parsing, constant-size aggregate report.
- zeroleak-detect: pure bounded per-field NFKC detection view, validators and versioned country profile; no record storage.

Record scan pipeline: local regular file -> bounded buffered reader -> strict format adapter -> per-field detector -> aggregate counters -> report only on successful EOF. No raw record crosses the report boundary. Planning and detection are separate; no implicit policy changes.

Future crates/interfaces are intentionally not empty scaffolds:
- transform: immutable input, validated output plan, release-scoped cryptographic tokens, explicit irreversible and reversible paths. Secret fields drop only.
- verify: independently recompute PK/FK/unique/row count and workload invariants on actual outputs.
- risk: threat-model-specific disclosure measurements; never blend into a universal safety rating.
- evidence: public data-minimized manifest separate from private detailed report, normalized schema and algorithm versions, output digest; signature only after independent review.
- wasm: browser interface once native contract is stable; bounded workers, offline bundle, no user-derived network calls.
- studio: English shared site-kit for the offline workspace, no third-party runtime assets, mandatory synthetic demo.

## ADRs

ADR-001: Ordered maps and typed metadata serialization rather than source-byte hashing. Preserve composite key order. Freeze canonicalization for v1; never silently modify hash semantics.
ADR-002: A policy is tied to an exact validated contract fingerprint to prevent accidental silent drift.
ADR-003: FK components represent column equality constraints, not discovered relationships. Key transforms are conservative (keep or shared text pseudonymization). Secret/unknown key fields are rejected rather than weakening privacy or destroying joins.
ADR-004: Runtime no-egress by construction in the current CLI (no networking code or networking dependencies intended). This does not establish a hardened OS sandbox or guarantee future browser isolation.
ADR-005: Rust 1.85.1 pinned for reproducibility at this milestone, not claimed to be latest. Upgrade through explicit test-gated change.
ADR-006: JSON is the sole policy encoding initially. YAML is deferred; alias limits and duplicate semantics will require dedicated analysis.


ADR-007: Explicit input format selection; no heuristic delimiter detection or silent repair. Unsupported nested data fails closed.
ADR-008: Detection normalization is limited to a derived view, never an input mutation. Shape/checksum evidence remains distinct from real identity and association.
ADR-009: Aggregate-only scan is deliberately data-minimized; no per-record or per-field-name exports, no raw values, no hashes. Counts are not differentially private.
ADR-010: A sequential scan has bounded retained state, but runtime scales with input length and detector complexity. Parallelism, Arrow/Parquet, and decompression are deferred to separate measured adapters.

## Phase 3 native release adapter

The Python/PyArrow adapter calls the unchanged Rust policy planner, reads explicit single-file Arrow IPC/Parquet tables, performs typed actions, stages and independently verifies each logical value plus PK/FK membership with a keyed SQLite index, then renames the staged directory. See RELEASE-V1.md. WASM does not execute this native adapter. The future native-Rust adapter remains a separate engineering target.

## Phase 4 analysis

Separate Python package zeroleak_analysis; verified-release evaluation and finite-grid simulation use typed Arrow tables, exact Fraction metrics and independent exact tuple relation checks. No Rust modifications, no automatic policy promotion. See ANALYSIS-V1.md.

## Phase 5 evidence layer

Signed public envelope (randomly salted private commitment) and private inventory with separate streaming file and artifact Merkle domains, runtime provenance, exact report bindings. Independent Python and Node verifiers do not import execution engine; semantic replay remains separate. See EVIDENCE-V1.md.

## Phase 6 portable runtime

The portable crate links the unchanged core, detect and ingest algorithms into a bounded import-free WASM module. A standalone HTML package embeds the module and one-shot Worker; WebCrypto independently validates the Phase 5 wire protocol. UI owns file selection and result presentation only. Browser processing and native release/analysis execution are explicitly separate. See [PORTABLE-V1.md](PORTABLE-V1.md).

## Phase 7 Studio

One deterministic HTML build embeds the existing Rust WASM byte-for-byte, the portable engine, exact synthetic simulation/inspection worker code, and local fonts; separate static homepage links to it. Main thread implements draft editing and revision state, graphs, file selection and explicit export. A dedicated single-use Blob Worker executes planner/scanner, evidence, simulation and imported objective inspection. No new native engine or protocol version is implied. See STUDIO-V1.md.

## Phase 8 local vault

The immutable snapshot format has two interoperable producers, a Python
native command and a one-operation WebCrypto worker. Both invoke the actual
Rust planner over authenticated metadata. Native plan-stdin accepts two
bounded frames without temporary metadata files. The Node verifier imports
no product modules. See [vault protocol](VAULT-V1.md).

## Phase 9 history

The native history module replays Phase 3 releases, uses Phase 4 datasets and
queries, and reuses the Phase 8 private output writer. The Studio worker
implements independent synthetic counts and bounded report consistency checks.
See [HISTORY-V1](HISTORY-V1.md).

