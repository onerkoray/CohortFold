# Roadmap

Sequential phase gates; no publication until explicitly authorized.

| Phase | Scope | Gate |
| --- | --- | --- |
| 0 | Product boundary, prior art, threat model | Technical scope documented; market/brand/code-overlap validation pending |
| 1 | JSON contract and policy compiler | Strict, deterministic metadata-only planner + tested CLI |
| 2 | Bounded CSV/JSONL/text ingestion and detection | Implemented; synthetic per-profile benchmarks, bounded parser, malformed and Unicode fixtures |
| 3 | Real multi-table transforms | Implemented reference adapter; PK/FK/null checks and independent replay |
| 4 | Workload utility and risk modeling | Implemented bounded reference analysis, declared constraints, exact finite-grid search |
| 5 | Evidence and independent verification | Implemented signed commitments, private byte proofs, independent Python/Node verification and replay |
| 6 | WASM adapter and offline builds | Native/WASM execution parity, no-egress runtime |
| 7 | Studio | Synthetic import-to-export, accessibility, matched OSS design |
| 8 | Local vault | Independent cryptographic review, reversible mapping opt-in |
| 9 | Cross-release risk | Controlled simulations, negative controls |
| 11 | Release hardening | Local candidate validated. Cross-host reproduction and external review pending |
| 12 | Launch decision | Explicit approval, brand clearance, public repo/site/DOI optional |

Phase 3 does not grant permission to release. Phase 4 measures declared risk and utility; these are not release approval. Phase 5 adds independent evidence and tamper-proofing. No new repo/server/payment/publication in this checkpoint.

## Phase 6 checkpoint

Portable v1 introduces the bounded Rust WASM runtime, standalone offline worker workspace, native–WASM differential tests and browser evidence verification. [Specification](PORTABLE-V1.md). Future phases: separately validate Firefox/Safari, broader performance coverage, fuzzing and independent audit, then product workflow and release hardening. Native large-format adapters remain separate.

## Phase 7 checkpoint

Studio v1 implements the responsive homepage/workbench, metadata graph and policy authoring, exact synthetic finite-grid simulation, imported native objective consistency, independent evidence/scanning, and an actual synthetic import/edit/compile/export workflow. Native transformation/replay and extended privacy analyses remain independent. See [Studio v1](STUDIO-V1.md). Next phase: local vault architecture, encryption/key lifecycle and independent review; no reversible mapping without explicit opt-in.

## Phase 8 checkpoint

Vault implementation and internal interoperability checks complete.
Independent external review of the protocol and key lifecycle is still
outstanding. Reversible indexing requires affirmative per-operation consent.
See [protocol](VAULT-V1.md) and [evaluation](PHASE8-EVALUATION.md).

## Phase 9 checkpoint

The private history engine, sensitivity controls, synthetic Studio explorer
and semantic replay are implemented. Broader held-out benchmarking, external
validation and release decisions remain separate work.

