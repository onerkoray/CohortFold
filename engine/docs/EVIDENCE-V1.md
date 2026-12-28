# Evidence protocol v1 — 0.5.0-preview.1

## Scope and assurance boundaries

A signed evidence envelope binds a private evidence manifest to a separately trusted Ed25519 public key. It is not a privacy certificate, regulatory approval, proof of correct computation, remote attestation, timestamp, transparency log, or zero-knowledge proof. Public verification checks a signature over an unopened commitment. Private verification additionally opens that commitment and rehashes every committed artifact. Semantic replay recomputes the Phase 3 release verification and optional Phase 4 evaluate report with source, output, policy, contract, pseudonymization key and matching runtime. These statuses are intentionally different. Optimization reports are not signed by this protocol: candidate simulations are not materialized releases.

## Components and dependencies

- Producer: Python, cryptography (Ed25519/SHA-256), PyArrow, existing Rust planner and Phase 3/4 reference adapters; previous Rust and analysis engine versions remain unchanged.
- Python independent verifier: stdlib + cryptography only; recursive split Merkle implementation separate from producer stack, no PyArrow, no release/analysis imports.
- Node.js verifier: Node standard crypto/fs, no npm packages, cross-language public, opening, whole-private and chunk verification. Does not execute Rust or Python. Both crypto adapters use existing vetted library implementations rather than implementing elliptic curves.
- Runtime manifest records first-party Python source digests, CPython/PyArrow/cryptography/OpenSSL versions, and planner binary is committed separately. This is observed local provenance, not proof that those bytes executed, not a complete environment/SBOM or remote attestation. Strict semantic replay requires current runtime inventory to match (including versions). Byte verification is portable and does not run the committed executable.

## Canonical encoding

Protocol documents are ASCII JSON, with object keys sorted lexicographically, no whitespace, no duplicate members, no floats, no non-ASCII input, integers in [0, 2^53-1], booleans/null, maximum depth 32; strings are JSON escaped. No trailing newline. All protocol identifiers/digests have fixed enums or printable ASCII patterns. This is a restricted ZeroLeak wire profile, **not** RFC 8785 JCS compliance. The exact canonical representation must equal the submitted bytes. JSON Schema describes shape; semantic validation, canonicalization, key pin, limits and cryptographic checks are authoritative. Reports may contain floating values and are committed as exact bytes (not canonical wire documents). 

## Cryptographic construction

All hashes SHA-256; all domains are ASCII strings beginning ZeroLeak/evidence/v1/ and terminating NUL (0x00). Big-endian unsigned 64-bit chunk index and chunk length. File chunks are exactly 1,048,576 bytes except the final chunk. Empty file has zero chunks. Fixed split rule follows the split-at-largest-power-of-two pattern in RFC 9162, without claiming CT compatibility.

- chunk leaf: SHA256(D("chunk") || uint64(index) || uint64(length) || bytes).
- file node: SHA256(D("file-node") || left32 || right32); empty root: SHA256(D("file-empty")).
- tree shape: one leaf is its hash; n>1 splits at largest power of two strictly smaller than n. No duplicate-last padding. The streaming producer combines equal-sized subtrees, then folds right; independent verifier recursively splits.
- per-file descriptor: id, role, optional table, byte length, full SHA256, chunk_count, Merkle root. Role/table ID must be unique and sorted; tables constrained to validated Rust identifiers. Bind source/output file bytes including Parquet/Arrow physical encoding, not abstract logical rows. Equivalent re-encoding changes evidence.
- bundle leaves: SHA256(D("artifact") || canonical descriptor); internal node domain "bundle-node"; empty domain "bundle-empty". Artifact tree leaves sorted by ID.
- private manifest: version, evidence_id, random 32-byte opening_nonce, scope, planner/analysis versions, format, chunk size, descriptors, bundle root.
- private commitment: SHA256(D("private-commitment") || exact canonical private manifest). The opening_nonce is inside that private manifest and remains secret when only public envelope is shared. Fresh random 32-byte evidence_id and nonce for every creation. Hiding rests on nonce secrecy and hash assumptions, not formal ZK or differential privacy. Same signer fingerprint remains linkable.
- signer ID: SHA256(D("signer-id") || raw 32-byte public key).
- signature: Ed25519 over D("signature") || canonical public body. Raw 64-byte signature lowercase hex; raw public key external (not trusted from envelope). No timestamps/certificates. Signature algorithm/version are fixed by protocol rather than negotiable.

The public body exposes protocol/version, purpose, evidence_id, signer_id, private_commitment, scope. No file hashes, table names, dataset IDs, counts, policy fingerprints, risk values, paths, salts, signing/pseudonymization keys or Merkle roots. Scope reveals whether optional analysis was replayed; signer fingerprint links envelopes. The private bundle (including nonce, reports, descriptors and observed runtime) is sensitive and must not be published accidentally.

## Creation

Validate contract/policy with trusted Rust planner; require existing Phase 3 output folder and existing private release manifest. Inventory exact bytes of contract, policy, planner, optional spec, source and output files, original release manifest. Re-run Phase 3 verify, optional Phase 4 evaluate (which itself verifies release); compare report digests, contract/policy/spec binding with snapshot. Rehash input inventory after replay. Generate canonical report bytes internally; no untrusted externally supplied report. Record runtime inventory before/after. Build signed commitment, run independent private verifier against staging directory, then rename new bundle on same filesystem. No overwrite. No raw records, data keys or signing keys copied. Requires trusted local paths; no adversarial concurrent filesystem/ABA protection, OS quota, disk encryption, fsync durability or secure erasure claimed.

## Key management and trust

Signing seed: 32 bytes generated by Ed25519 library OS CSPRNG; public key raw 32 bytes. Keygen creates exclusive private directory with 0600 key file and no overwrite on POSIX; private permissions checked on signing; Windows ACL not verified. Separate from Phase 3 32-byte pseudonymization key (equal bytes rejected). Raw private seed at rest is unencrypted. Protect with OS filesystem vault/encryption or HSM in future; never put keys in Git, chat, logs or artifact bundle. Do not use RFC test seed in real operations. Public key must be obtained through a trusted independent channel, then pinned locally. Optional expected evidence ID and required scope can prevent accepting a different valid envelope or intentional scope downgrade **when furnished by the caller**. No trusted time, revocation service or automatic replay detection; external verifier policy must retire keys, preserve expected envelope IDs and authenticate replacements. A compromised or dishonest signer can sign false claims; semantic replay detects discrepancies against trusted artifacts, not certainty of privacy.

## Independent verification

Public: check wire format, enums, signature and pinned key, optional ID/scope. Does not access private data.
Private: verify public, open commitment, validate exact role/table coverage and tree/order, hash all committed files including reports/runtime without executing code, reject extra output/bundle files. Source directory extras are outside the declared contract, not certified. Compare contract table set with descriptors. Reports are byte-integrity checked, not semantically trusted. Same exact planner binary is needed for private byte verification, not executed by verifier.
Chunk: require signed private opening, artifact ID, signed chunk count/length, index and bottom-up sibling list. Orientation derived from index/tree size, not supplied flags. Reject short/long path, invalid index, wrong evidence ID or changed chunk; membership does not establish whole-file availability or semantic correctness. Proof generation reads full file and checks descriptor. Private proof only — sharing leaf witnesses or private manifest leaks sensitive information. Detached chunk must be supplied separately; proof file contains no chunk bytes.
Replay: verify private bytes, compare current runtime inventory, re-run existing release and optional analysis, compare exact generated report bytes, verify private again. Requires token key. It is implementation-level replay with previous independent release oracle, not independent external audit.

## Limits

8 GiB per file, 64 GiB aggregate declared artifact bytes, 270 descriptors, fixed 1 MiB chunks (8192 maximum per file), 4 MiB wire/report cap, public/proof cap 8192 bytes, 14 sibling bound. Producer retains O(log n) Merkle stack, verifier retains O(n chunks) hashes capped at 8192; proof generation retains leaves, does not cache tree. File decoding only in semantic replay; use prior Phase 3/4 resource limits. Trusted paths required; native-library predecode allocations and denial-of-service hard OS isolation not addressed.

## Private detached proof example

Generate the proof and extract the matching chunk privately (the proof contains no chunk bytes). Here planner is an example non-data artifact; do not share actual sensitive witnesses.

```sh
python -m zeroleak_evidence prove-chunk --bundle local-evidence --trusted-key local-signing/signing.pub --artifact-id planner --file target/release/zeroleak --index 0 > local-proof.private.json
dd if=target/release/zeroleak of=local-block.private.bin bs=1048576 count=1
python -m zeroleak_evidence.verify_cli chunk --bundle local-evidence --trusted-key local-signing/signing.pub --proof local-proof.private.json --chunk local-block.private.bin
node scripts/verify-evidence.mjs chunk --bundle local-evidence --trusted-key local-signing/signing.pub --proof local-proof.private.json --chunk local-block.private.bin
```
