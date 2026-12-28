# Contract and policy specification v1

This is an implementation-level specification, not an open standard.

## Contract

`schema_version: 1`, `dataset_id`, nonempty `tables` map and `relations` map. Table and column IDs use ASCII [A-Za-z_][A-Za-z0-9_]{0,63}. Physical source names (including Unicode) will need an explicit source mapping in the ingest phase. No real record values or secrets may occur in metadata or identifiers.

Each column has `data_type` (text, integer, boolean, date, decimal), `nullable` and declared `sensitivity` (public, direct_identifier, quasi_identifier, secret, unknown). Each table's ordered primary_key is optional in meaning (empty array means no declared PK), but required as a member. PK columns must exist, be distinct, and be non-nullable. Non-PK unique constraints are deferred. Actual null, uniqueness, numeric ranges and equality semantics are not checked.

Relations must reference the complete ordered declared primary key. From/to arrays have equal nonzero length, unique columns, types must match, tables and columns must exist. Self references and cycles are permitted. Nullable FK columns are permitted at schema level; actual null matching semantics are deferred.

Limits: 8 MiB per encoded document (CLI and parser), 128 tables, 4096 columns in aggregate, 4096 relations, 64 columns per key. JSON parser nesting limit enabled. Unknown members and duplicate object keys are rejected at all levels. Object keys are case-sensitive.

## Policy

`schema_version: 1`, `policy_id`, `release_id`, `contract_digest`, and a complete map of rules keyed by table.column. Exact binding to the contract digest is mandatory. Missing or extraneous rules fail closed.

| Action | Valid metadata | Semantics at planning stage |
| --- | --- | --- |
| keep | public fields | Candidate to leave unchanged |
| drop | non-key fields | Candidate to remove field entirely |
| redact | text non-key fields, non-secret/known | Candidate irreversible text replacement |
| pseudonymize | text, non-secret/known | Candidate release-scoped, namespace-bound token |
| bucket | integer non-key, width 2..i64::MAX, not direct_identifier/secret/unknown | Candidate numeric generalization |

Actual redaction literal, integer boundary/overflow, Unicode normalization, equality encoding, token entropy and collision handling will be specified when transformations are implemented. No implicit key or nonce generation. `release_id` is a metadata label, not a cryptographic key. Future execution must use fresh keys per release and explicit policy for cross-release linkage.

For each connected component of declared FK-to-PK column pairs, all actions must be identical and either keep or pseudonymize with the identical namespace. Standalone PK columns form singleton components. Pseudonymized unrelated components and non-key fields cannot reuse a namespace. These checks only prevent certain structural planning errors; they do not prove transformed uniqueness or confidentiality.

## Fingerprints and deterministic plan

Hash = lowercase "sha256:" followed by the SHA-256 hex encoding of domain ASCII bytes + one zero byte + compact UTF-8 serde_json serialization of the typed structure. Domains: zeroleak-contract-v1, zeroleak-policy-v1. Struct member order is declared in model.rs; ordered map keys sort lexicographically; arrays retain order; action tag precedes its parameters. No whitespace, wall clock, input path, or random values in the hash. No raw record hash is computed. Hashes are metadata change detectors, not signatures or proof of authenticity; keep private.

Canonical field order for external independent implementations:
- contract: schema_version, dataset_id, tables, relations
- table: columns, primary_key
- column: data_type, nullable, sensitivity
- FK: from_table, from_columns, to_table, to_columns
- policy: schema_version, policy_id, release_id, contract_digest, rules
- action: kind, then namespace or width when present.

Plans are versioned and always marked planned_not_executed. The serialization used for user-facing pretty JSON may differ in object member presentation; the semantic object is stable. Schema and policy hashes are provided, not a public certificate.

## Diagnostic codes and CLI

Exit 0 metadata valid / planned, 1 rejected semantic contract or policy, 2 malformed input / usage / read error, 3 internal/output error. Non-success writes no success JSON. Diagnostic codes ordered by code then location with duplicates removed. Filesystem paths and invalid identifier strings are not echoed. Valid identifier locations can be private; do not share diagnostics without review.

Contract errors include unsupported_schema_version, invalid_identifier, contract_size_limit, empty_table, invalid_primary_key, missing_primary_key_column, nullable_primary_key, missing_relation_table, invalid_relation_arity, relation_target_not_primary_key, relation_type_mismatch, missing_relation_column.

Policy errors include policy_size_limit, invalid_field_reference, contract_digest_mismatch, unknown_policy_field, missing_policy_rule, restricted_field_must_drop, sensitive_field_cannot_keep, action_requires_text, invalid_integer_bucket, direct_identifier_cannot_bucket, key_action_not_preserving, inconsistent_key_component_action, namespace_reused_across_key_components, undeclared_namespace_reuse.

Parsing and I/O codes are in strict_json.rs and CLI main.rs. JSON Schemas describe shape, not all semantic constraints and not duplicate keys. The Rust validator is authoritative.
