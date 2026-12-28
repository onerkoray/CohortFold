# Phase 8 evaluation protocol

## Scope and estimands

The unit of functional comparison is one snapshot, operation or mapping.
The three implementations use Python cryptography, WebCrypto in a dedicated
Chromium worker, and Node crypto. They share a wire specification and can
share underlying cryptographic implementations. The independent Node reader
imports no product code. These are implementation comparisons by the project
author. Independent external review remains a release gate.

| Hypothesis | Test | Failure condition |
|---|---|---|
| Lossless storage | Native and browser create, rotate and reopen projects with Unicode and binary files | Any mismatch in declared metadata, bytes or generation |
| Integrity and input handling | Alter a field at a time, swap components, truncate, append, substitute a wrong password or digest | Accepted modification or visible protected output on rejection |
| Mapping semantics | Compare Arrow and Parquet on two linked tables and independent Node HMAC calculations | Duplicate/conflicting mappings, cross-scope resolution, changed UTF-8 or stale key accepted |
| Consent and retention | Test missing consent, reset, leaving pane, active cancellation, automatic 30-second clear, old backup | Unauthorized application output or incorrect revocation claim |
| Portability | Browser opens native snapshot, Python opens browser snapshot, Node verifies both | Different authentication or token results on identical input |

Fixtures include Greek, Cyrillic, Latin, Chinese/Japanese characters, emoji,
leading/trailing spaces, literal markup and canonically equivalent but distinct
strings. Native integration uses seven customer identifiers and fourteen linked
orders in both file formats. The independent harness creates 20,000 synthetic
identifiers and a mismatched but authenticated control. Keys are generated
inside each test and disposed with temporary directories. The repository
contains no reusable production key. Known-answer checks include AES-256-GCM
for the all-zero 96-bit IV and 128-bit plaintext with zero key and empty AAD,
HMAC-SHA256 RFC 4231 case 1, and an additional PBKDF2 comparison with hashlib.

Five fresh seal/open pairs per input size include password derivation, data-key
wrapping/unwrapping, random material on writes and binary AEAD work. Input
generation, JSON serialization, planner, storage and browser overhead are
excluded. Wall-clock perf_counter on a shared host, no isolated cores or fixed
frequency. Retain every sample. The median is descriptive. No causal scaling,
timing side-channel, device-wide speed or confidence claims are supported.
These timings do not estimate offline password-guessing cost.

## Threat model and review checklist

* An observer can possess encrypted copies and alter files. Limits and magic
  are checked before the fixed-cost KDF. Both layers use authenticated
  encryption. A recorded current digest in a separate trusted channel can
  detect replay or snapshot substitution. Same-family revisions can fork.
* An observer can infer lengths, identifiers, revision relationships and
  activity. Pseudonyms reveal equality and frequency within a scope. An
  authorized recipient can copy plaintext. A passphrase holder can create
  new authenticated snapshots. The vault does not authenticate a publisher.
* Weak or reused passphrases permit offline guessing. Browser compatibility
  motivated the fixed PBKDF2 profile. It is CPU-based and lacks memory
  hardness. Review KDF cost, migration, randomness, backup access, key
  separation and incident response before deployment. Future profiles
  must use a distinct version and explicit migration.
* Inputs, source directories and planner binaries must be trusted locally.
  The owner must enforce private filesystem permissions, retention and backup
  policy. Native publication requires a filesystem supporting hard links.
  Out-of-space, permission or sync failures can leave incomplete output
  directories or private temporary files. A restore writes two separate files.
* Compromised OS/browser, malicious extensions, malware, keyloggers, browser
  password managers, screen capture, swap, core dumps and full memory
  inspection are outside the protection boundary. Workers terminate after
  operations. Best-effort buffer clearing cannot scrub all copies. Chromium
  tests run without OS sandbox in a container. They measure application
  controls and CSP. Test-only fixtures never contain real data.
* Independent review should check the protocol, dependency provenance,
  cross-platform filesystem semantics, consent UI, crash handling, stale
  copies, CLI integration and key compromise procedures. External audit,
  compliance validation and production authorization are pending.

## Reproduce

Use the source archive. With the pinned Rust toolchain, Python requirements,
Node and Chromium available, run from the project root on Linux.

```sh
cargo build --release --locked -p zeroleak-cli
cargo build --locked -p zeroleak-cli
cargo test --workspace --locked
python -m pip install -r requirements-release.txt -r requirements-evidence.txt -r requirements-portable-test.txt
python -m playwright install chromium
python scripts/build_studio.py
PYTHONPATH=. python tests/vault/native.py --report /tmp/vault-native.json
PYTHONPATH=. python tests/vault/independent.py --report /tmp/vault-independent.json
PYTHONPATH=. python tests/vault/browser.py --report /tmp/vault-browser.json
PYTHONPATH=. python tests/studio/browser.py
python -m unittest discover -s tests -v
```

Use the bundled WASM or rebuild it following PORTABLE-V1.md. An installed
Chromium executable can be selected via CHROMIUM. Run without Python -O,
which disables test assertions. The native release and analysis prerequisites
remain unchanged. No external service or actual release is needed.

## References and interpretation

1. [NIST SP 800-38D](https://doi.org/10.6028/NIST.SP.800-38D), GCM and authentication of associated data.
2. [NIST SP 800-132](https://doi.org/10.6028/NIST.SP.800-132), password-based key derivation in storage applications.
3. [W3C Web Cryptography API](https://www.w3.org/TR/WebCryptoAPI/), platform API and algorithm behavior.
4. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), PBKDF2-HMAC-SHA256 iteration guidance. The chosen value is an engineering parameter. OWASP password storage guidance does not certify this file format.
5. [RFC 4231](https://www.rfc-editor.org/rfc/rfc4231), HMAC test vectors.

The wire format and application limits are project decisions. The references
do not establish certification, formal security or suitability for a specific
regulated workload.
