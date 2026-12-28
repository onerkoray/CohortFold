# Product scope and Phase 0 checkpoint

## Mission

Inspect, transform, and verify structured data before sharing — locally, with measurable privacy and utility trade-offs. The independent product hypothesis is data **release** verification, not a generic PII remover, database administration tool or test-data generator.

Related portfolio boundaries:
- CloakDB: DB-centric masking policy and enterprise test-data workflow.
- Stunt: referentially complete test data subsets and deterministic masking.
- trueup: row-level comparison and reversible synchronization.
- ZeroLeak: file/data-pack release review, workload-aware privacy/utility evaluation, repeated-disclosure analysis and local evidence.

No existing code was imported. Their implementation and API compatibility still need review before sharing components. Phase 0 technical decisions are made; user discovery (5–10 practitioners), trademark/domain/package name clearance, competitor experiments and independent-repo go/no-go remain open. The working title is intentionally not a security promise. This development checkpoint is provisional and does not authorize publication.

## Decisions
- Build a pure Rust core with deterministic, versioned metadata and explicit policy; native CLI first; WASM later.
- JSON only in v1; CSV/JSONL record input comes in Phase 2; Parquet after the streaming abstraction.
- Fail closed on missing rules or unknown classification; an explicit drop is required.
- Design for international data without country-specific assumptions; detector profiles and standards will be versioned and sourced in a later phase.
- No cloud, LLM, external networks, paid API or telemetry at runtime.
- No absolute risk score, anonymization guarantee, compliance certification or automatic third-party upload.
- No reversible vault or cryptography other than metadata fingerprints in Phase 1.
- All repository material is English; sample identifiers are synthetic; no personal device traces or contact details.
- Private development, Apache-2.0 preview; no publishing, account setup or paid infrastructure.

## Phase 1 acceptance
1. Input syntax, version, metadata types, declared relations and resource bounds enforced.
2. Every field explicitly planned; action compatibility, namespace consistency and exact contract revision verified.
3. Same semantic ordered input generates the same plan; presentation formatting does not affect fingerprints.
4. Reproducible tests, independent golden vector, documented limitations and packaged source.
5. No record transforms or privacy claims.

Market validation and source review are separate Phase 0 exit gates. The technical foundation can be explored privately while they remain open.

## Phase 2 acceptance

Implemented: bounded local streaming CSV/TSV/semicolon/JSONL/text, versioned international candidate profiles, synthetic accuracy and performance protocols, adversarial parser and output-minimization tests. Arrow/Parquet, XML, spreadsheet binary formats, other encodings, nested JSON and complete PII coverage are explicitly outside this checkpoint. No policy is silently changed by scanner evidence.
