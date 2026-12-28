# Threat model and trust boundaries

Scope: v0.2.0 private metadata planner and bounded local candidate scanner. The future product goal is local data release engineering, not a universal security tool.

Assets: user records (accepted only by local scan), schema and classification metadata, future mapping vault, policies, release outputs, private diagnostics, dependency/build integrity.

## Current threats and controls

| Threat | Control | Residual risk |
| --- | --- | --- |
| Ambiguous JSON/duplicate members | Strict parser, deny unknown fields, typed actions | Parser/dependency vulnerabilities, no fuzz campaign yet |
| Unbounded input | Bounded read, nesting and object-count limits | CPU/RAM still scale; direct library callers must bound their inputs |
| Silent schema drift | Policy bound to exact metadata digest | Deliberate reapproval can be incorrect; hash is not authentication |
| Accidental raw identifier leakage | Restricted IDs, generic parse/I/O errors; scan emits generic error codes and aggregate counts only | A valid identifier can be sensitive; reports are private, not public |
| Secret retained through a rule | Declared secret/unknown must drop | Candidate scanner is separate from policy; mislabeling as public remains possible |
| Broken relational plan | Ordered PK/FK checks, homogeneous actions, distinct namespaces | Actual data, collation and collisions not validated |
| Untrusted filesystem | Local CLI checks regular-file status, bounded read | Use trusted local paths; race/symlink or special filesystem attacks outside current sandbox; not hardened against adversarial local OS |
| Dependency compromise | Pinned toolchain, lockfile, CI read-only | No independent audit or current advisory certification |
| Exfiltration | No networking functionality in first-party core/CLI | OS, shell wrappers, malicious binary/dependencies, user exports, logs are outside trust boundary |

## Phase 2 attack surface

| Threat | Control | Residual risk |
| --- | --- | --- |
| Record/field floods | Byte, row, field, column and normalization caps; no report after error | Not a process memory/time quota; OS-level isolation still required |
| CSV ambiguity | Strict framing, doubled quotes, CRLF and multiline fixtures, 16,807 exhaustive short framing mutations | Dialect diversity; no silent repair |
| JSONL ambiguity | Strict duplicate-member rejection, scalar-only top-level object | No nested ingestion; numeric representation may lose exact lexical precision |
| Unicode evasion | NFKC and selected digit/invisible mappings; control indicators | No universal confusable or language coverage; normalization can cause false positives |
| Spreadsheet formulas | Candidate warning only | No export or sanitization yet |
| Report leakage | No names, values, paths, row locations or raw hashes in scan; generic failures | Counts are sensitive; memory, filesystem, swap and shell history not protected |
| False trust in checksum | Four evidence tiers and explicit limitations | Assignment, ownership, context and completeness remain unknown |

## Later phases: required security design
- Secret values never reversible. Keyed tokenization with explicit release/domain separation, collision checks and actual key/foreign-key invariants. Never use a deterministic encryption nonce.
- Vault opt-in, audited AEAD and KDF, unique nonces, separate protected mapping, no plaintext logs. User approval of the restored result. Loss of key means loss of recoverability; no claims of guaranteed memory zeroization.
- Browser offline distribution: locally bundled and pinned JS/worker/WASM, no remote fonts or analytics; CSP including connect-src none and form-action none; test with synthetic canaries, inspect network behavior across all supported flows. Initial download is distinct from offline runtime.
- Ingestion limits, Unicode/confusable handling, malformed files, Parquet decompression budgets, CSV formula-injection controls. No PDF/OCR until robust redaction and extraction tests.
- Release outputs remain potentially identifying. Repeated disclosures, quasi-identifiers and downstream AI/third-party transfers are separate risks. No compliance or anonymization guarantee. No public raw data/metadata or private manifest.
- Threat model and security review are blocking gates for production release. Independent review is not yet conducted.

## Phase 3 release threat extension

HMAC key separation, exclusive local key creation, non-copying of input metadata, disabled Parquet statistics, private keyed index, staged output and independent replay mitigate accidental disclosure and broken data relationships. They do not mitigate incorrect sensitivity labels, compromised local OS or PyArrow, malicious decompression allocations, crash residue, key loss/guessing, repeated-release linkability, or output re-identification. Input digest checks detect ordinary concurrent changes, not hostile ABA races. No full no-egress proof or external audit. See RELEASE-V1.md for exact semantics.

## Phase 4 model risk

Declared QIs, sensitive attributes and workloads can omit material risks or be intentionally misconfigured. Unknown and infeasible candidates are excluded; no universal risk score or automatic release decision. Private aggregate metrics, search results and hashes may themselves disclose information. Bounded in-memory reference analysis retains decoded records; no OS memory quota, zeroization or population linkage guarantee. See ANALYSIS-V1.md.

## Phase 5 evidence and trust

External key pin is mandatory; ID and scope pins are optional application anti-substitution controls. A signature proves authenticity relative to that key, not the truth of its report. Private opening/byte verification and semantic replay are distinct. No revocation service, timestamp, remote attestation, zero-knowledge or public privacy proof. A dishonest signer or simultaneous filesystem changes are outside the integrity-only guarantee. The private bundle is sensitive.

## Phase 6 portable trust boundary

The browser package blocks application network access with CSP and no networking code; workers are fresh and time bounded, and WASM has no host imports and a maximum linear memory. Transfer detaches sender buffers; result text is not interpreted as HTML. CSP is defense in depth, not formal isolation of browser internals, extensions or the OS. No secure erasure, browser process quota, or universal side-channel claim. Live CSP probes and differential/mutation tests are documented in Phase 6 evaluation.

## Phase 7 Studio

A draft revision change invalidates previous plan exports; explicit contract rebind is necessary for changed metadata and only Rust can validate the resulting policy. Pair import is atomic after raw Rust parsing and coverage/binding checks; reserved object identifiers and large editing graphs are refused. Simulations use synthetic records only; they do not estimate real populations or substitute for native transforms. Imported objective reports are untrusted and checked for structural/exact-vector/frontier consistency, never authenticated or semantically replayed. One-shot job IDs, revision/epoch gates, bounded inputs, worker termination, text-only rendering, CSP and no automatic persistence reduce accidental disclosure. Clipboard, explicit downloads, browser/OS remnants, extensions, cache and package provenance remain trusted/residual risks.

## Phase 8 local vault

The [Phase 8 threat model and evaluation](PHASE8-EVALUATION.md) covers
offline file possession, integrity controls, deliberate replay, key separation,
storage trust, plaintext lifetime and remaining review requirements.

## Phase 9 history

Trust the release bundle owner, planner, host, directories, dates and unit
identity semantics. Combined aggregates and hashes are sensitive. A known
trajectory is a stronger assumption than visible label equality. Replay
tests internal consistency against supplied inputs. It cannot establish
the original custody, truth, completeness or timestamp of those inputs.
