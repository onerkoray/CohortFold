# Security policy

CohortFold 1.0.0-rc.2 is an unsigned evaluation build. Use synthetic data only. Independent security review is outstanding.

Do not submit actual sensitive data, secrets, local file paths, or patient/customer information in bug reports. Use minimal entirely synthetic reproductions. Use [GitHub private vulnerability reporting](https://github.com/onerkoray/CohortFold/security/advisories/new). If it is unavailable, request a secure channel through the maintainer’s public profile without disclosing details. Never file a vulnerability in a public issue.

The current threat model is documented in engine/docs/THREAT-MODEL.md. A passing metadata validation does not prove privacy, correct PII classification, referential integrity of data, or regulatory compliance.

A successful scan is candidate evidence only. Do not publish aggregate counts without separate disclosure review. Use trusted local paths; no OS sandbox, secure erasure, runtime egress trace or independent security audit is claimed.

Phase 3 handles records and keys: use only trusted local directories and high-entropy independent release keys. Output and private manifest remain sensitive; permissions are not cryptographic isolation. PyArrow may allocate while decoding malformed/compressed inputs before application limits can be checked. No sandbox, secure deletion, external cryptographic audit or attack-resistant crash recovery. See engine/docs/RELEASE-V1.md.

Phase 4 reports are private, not anonymization certificates. Selected QIs, distinct-l, t, utility and finite-grid Pareto status only describe explicitly modeled inputs. No population risk, differential privacy or repeated release guarantees.

Evidence layer: Ed25519 signing keys stored as raw private seed, no encryption at rest; keep separate from token key, protect with trusted local vault, do not distribute private bundle. Public signatures and unopened commitments do not prove privacy. See engine/docs/EVIDENCE-V1.md for trust/pinning, replay, revocation limitations.

## Portable runtime

See [Portable v1](engine/docs/PORTABLE-V1.md). Verify the offline package digest; treat browser/OS/extensions as trusted, input and output as sensitive. The worker and CSP limit intended execution and network access, not every browser/OS side channel. Browser cleanup is not secure erasure. No private signing key is accepted by the portable verifier, and trust in a public key must be established independently.

## Studio

See [Studio v1](engine/docs/STUDIO-V1.md) for editor/import boundaries, synthetic simulator and native report limitations. A compiled plan is a metadata review only. Workbench files and results remain in session memory; clearing/reset is not secure erase. Native report inspection recomputes dominance, not source authenticity. Browser/headless tests do not certify OS sandboxing or general browser security.

## Phase 8 · encrypted local vault

Read [key custody and recovery](engine/docs/VAULT-V1.md) and the
[threat model](engine/docs/PHASE8-EVALUATION.md) before use. Keep private snapshots,
receipts, passphrases, release token keys, attachments and decrypted output
outside version control, release directories and evidence bundles. Rotate
affected keys independently. Old copies can still be opened. Run only trusted
binaries. Preview for synthetic validation pending external review.

## Phase 9 · release history

Restrict access to all input directories, comparison manifests and private
aggregate reports. Never use an untrusted history manifest or recycled source
IDs. Verified input replay is separate from Studio arithmetic checks.
The engine has no public identity lookup. See [history custody](engine/docs/HISTORY-V1.md).

## Private handling

For this release candidate see [security controls and residual
risks](engine/docs/HARDENING.md). Use one owner-only regular file per secret.
Do not rely on hard-linked aliases or symbolic links to release directories.
Verify inventory on a freshly extracted checkpoint before running software.
The release is unsigned. Obtain it through a trusted distribution channel.
