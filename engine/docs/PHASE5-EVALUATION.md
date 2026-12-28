# Phase 5 evaluation protocol

## Primary references
- RFC 8032, EdDSA/Ed25519: https://www.rfc-editor.org/rfc/rfc8032 (test vector #1).
- RFC 9162, Certificate Transparency v2 (Merkle split/inclusion concepts): https://www.rfc-editor.org/rfc/rfc9162
- Cryptography Ed25519 API: https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/
- RFC 8785 JSON Canonicalization Scheme: https://www.rfc-editor.org/rfc/rfc8785 (comparison; ZeroLeak uses narrower ASCII integer wire profile, not JCS).

## Research hypotheses and controls
H1: streaming accumulator and independently implemented recursive split agree even for empty, non-power-of-two and repeated chunks; test 258 tree sizes, 1,225 small inclusion paths, bad data, truncated and extra sibling proofs.
H2: changing any committed artifact, manifest, nonce, signature or scope fails independent verification without logs of sensitive data. A valid signature over a false report passes byte integrity but must fail semantic replay. Distinct signing/token seeds, untrusted public key, valid signature with wrong expected identity/scope, signed but omitted contract table, extra files, canonical/duplicate key mutations.
H3: independent Node.js verifier establishes cross-language parity for actual synthetic public signatures, private file roots and chunk proofs; external OpenSSL CLI independently verifies signed message. Libraries may share crypto backend ancestry; no claim of independently invented curve implementation or formal proof.
H4: raw-file hashing scales linearly with bytes; inclusion verification after obtaining siblings uses logarithmic path length, but proof generation currently rereads full file. Public verification size does not depend on dataset count. Measure rather than infer performance.

## Reproduction

Linux, Python 3.12, cryptography 50.0.0, PyArrow 25.0.1, Node 24 tested. Build unchanged Rust v0.3.0 planner (or use trusted prebuilt), install both requirements files for producer. Python verifier requires cryptography only; Node script requires no packages.
```sh
cargo build --release --locked -p zeroleak-cli
python -m unittest discover -s tests -v
python -m benchmarks.evidence_benchmark
```

The file benchmark makes deterministic synthetic 1, 64, 512 MiB files plus a seven-byte final chunk. Three fresh subprocesses per operation, generation excluded; includes import/startup, raw SHA256 + Merkle hashing, independent recursive verification, proof generation and first/last membership checks. No filesystem cache clearing or dedicated hardware; timings exploratory. Peak RSS via wait4 can include a parent pre-exec watermark, especially integration workers spawned by PyArrow parent. Signature microbenchmark uses 1000 Ed25519 operations per direction excluding key generation. End-to-end phase3/4 synthetic datasets of 300 and 6000 records; one trial per size, includes actual report replay, public/private verification separately, semantic replay and evidence size. No user data or real signing keys persist.

Academic claims are engineering observations, not proofs of collision resistance, anonymity, semantic truth of third-party statements, source/runtime execution attestation, external audit, or certification. Need independent external security/code review, fuzzing of canonical parser and native codecs, cross-platform CI, reproducible dependencies/toolchain, OS resource controls and governance before production use.

The standalone public interoperability vector is signed with the publicly known RFC test seed; never trust it for real releases. It intentionally does not represent a materialized release. Verify with Python and Node.
