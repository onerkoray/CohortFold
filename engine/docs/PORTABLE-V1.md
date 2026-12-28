# Portable v1: offline Rust WASM and independent evidence verification

Status: research preview; portable package v0.6.0-preview.1. The CLI, planner, release and analysis/evidence protocols retain their existing versions and semantics. This is not a privacy certificate.

## Design and trust boundaries

```text
Local file picker -> bounded ArrayBuffer -> transferable message
                                          -> new dedicated Blob Worker
                                             | Rust WASM (validate/plan/scan; same libraries)
                                             | WebCrypto (signature/opening/chunk)
                                          <- bounded result / fixed rejection code
                         main thread -> textContent -> terminate / revoke Blob URL
```

The page embeds the audited worker source and the compiled Rust module, including a deliberate synthetic demo. No script, font, WebAssembly or data fetch occurs at runtime. There is no service worker, upload endpoint, analytics, application storage, CDN, or network import. The page is a self-contained file, not a PWA. The browser and OS remain trusted; extensions, malicious browsers, compromised builds and user copying are outside the guarantee. Browser process isolation is not equivalent to an OS sandbox; worker heap cleanup is not verifiable secure erasure. File pickers, browser history, OS swap/crash dumps and clipboard are outside the application's control.

The exact embedded script/style hashes are computed by the build. Policy uses `default-src 'none'`, `connect-src 'none'`, a narrow `script-src` hash and `'wasm-unsafe-eval'`, and `worker-src blob:`. No `unsafe-inline` or `unsafe-eval`. A Blob worker inherits its creator's CSP; actual online same-origin probes are part of the test cohort. The app never evaluates user-controlled code. All result rendering uses textContent. The client receives private aggregate scan metadata or plan schema identifiers; counts and metadata may be sensitive. No release approval is emitted.

## Rust ABI v1

Target: `wasm32-unknown-unknown`, pinned Rust 1.85.1, release with thin LTO and aborting panics. The bridge depends only on the existing core, ingest, detect and serde_json crates. It exports a C-compatible ABI with four functions and linear memory. There are no host imports or WASI. The byte protocol is JSON only at result boundary; no JavaScript implementation duplicates planner or scanner logic.

| Function | Meaning |
|---|---|
| zl_abi() -> u32 | ABI version, exactly 1 |
| zl_reserve(slot,len) -> u32 | Reserve zero-initialized Vec, return pointer (0 on invalid request) |
| zl_run(mode) -> u32 | Consume slots once, execute, return bounded result length (0 for repeat) |
| zl_result_ptr() -> u32 | Borrow result location for immediate host copy |

Slots 0 and 1 are contract/source and optional policy. Modes 1 validate, 2 plan, 3 CSV, 4 TSV, 5 semicolon, 6 JSONL, 7 text. All sizes are unsigned bytes; no use of Rust raw-pointer dereference or unsafe blocks. The exported no-mangle attributes are isolated at the ABI boundary. The host writes only to its reserved segment and refreshes its memory view after every allocation, since growth invalidates old views. The host must not alias, mutate arbitrary memory or call during copies. No instance is reused; the worker terminates on completion, error, cancellation or deadline.

Per Rust input: 8 MiB; output: 8 MiB; scan records: 250,000. Row/cell/column limits are the native defaults. WASM maximum linear memory = 128 MiB (2,048 pages), not a limit on browser overhead. User job deadline = 30 s including file read and worker startup; worker compute includes WASM compile, instantiate and execution. A memory trap fails closed and yields no result. This bounded browser profile is not the native large-file/Arrow streaming path. Native semantic equivalence is evaluated using the same input/row limits, JSON structural equality, and native stderr on error/rejection. Transport refusal, memory trap and timeout are separate outcomes; no guarantee about identical host failures, timings or memory behavior.

## Worker protocol

Request has exactly `v,id,op,inputs,expected,scope`; v=1, id=32 lowercase hex digits, op enumerated; each input is ArrayBuffer, fixed arity and bounded before execution. Only evidence modes accept optional expected evidence ID/scope. Unknown fields, version, operation, unexpected expectations or oversize inputs fail closed. Transfer detaches the sender's buffers; no SharedArrayBuffer, service worker, multiplexing or retained module. The UI validates job ID and response version; stale jobs cannot update the result. A single result carries status or a fixed aggregate error code. Elapsed time is descriptive, not part of canonical engine output.

## Independent portable evidence verifier

WebCrypto SHA-256 and Ed25519, separate from both Rust core and native Python producer. Strict v1 canonical ASCII JSON check rejects duplicate keys, alternate field order/spacing, invalid UTF-8, non-integer numeric encodings, unknown fields and depth >32. The printable ASCII subset suffices for all v1 identifiers/hex/version fields. Public modes use a 32-byte **externally trusted** raw public key; a signed embedded key alone is not trusted. Optional ID and scope pinning bind expected context. The verifier compares the domain-separated key ID, validates signature and protocol/purpose. No fallback when Ed25519 is unavailable.

Opening verifies the private commitment over canonical manifest bytes, required roles, table coverage pairing, artifact sizes/counts, sorted unique IDs and domain-separated binary Merkle artifact root. Chunk mode verifies evidence ID/artifact/index, exact chunk size and RFC9162-style split siblings to root, consuming every supplied sibling. Manifest cap 4 MiB, envelope/proof 8 KiB each, chunk <=1 MiB. Outputs disclose only status, evidence ID and scope. Neither opening nor chunk verification is complete file integrity, semantic replay, source provenance, or an anonymity guarantee. Full release/analysis replay and directory inventory remain native-only.

## Build and use

```sh
rustup target add wasm32-unknown-unknown
sh scripts/build_portable.sh
# open dist/ZeroLeak-Offline.html directly in a supporting browser
cargo build --release --locked -p zeroleak-cli
node tests/portable/parity.mjs
python -m pip install -r requirements-evidence.txt -r requirements-portable-test.txt
node tests/portable/worker.mjs
python -m playwright install chromium
PYTHONPATH=. python tests/portable/browser.py
```

First source build needs the pinned toolchain/locked dependencies; offline build needs a populated cache. Runtime HTML is completely self-contained. The build script does not download extra JS dependencies. It remaps checkout and registry paths in the binary. The standalone distribution includes the original Cargo and Rust license notices; regenerate them with `python scripts/collect_portable_licenses.py` after fetching the locked crates. Verify the package SHA-256 manifest separately before open. Currently tested in Chromium; Firefox/Safari compatibility requires dedicated validation. For a future web distribution, use explicit HTTP CSP/permissions policies, anti-framing headers and signed provenance; the standalone file does not have response headers. No publication in this phase.

## References

- Rust compiler target documentation: https://doc.rust-lang.org/stable/rustc/platform-support/wasm32-unknown-unknown.html
- CSP worker-src and worker inheritance: https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/worker-src and https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy
- CSP connect-src and script-src: https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/connect-src and https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src
- Web Crypto verification: https://developer.mozilla.org/en-US/docs/Web/API/SubtleCrypto/verify
- Existing wire spec: [EVIDENCE-V1.md](EVIDENCE-V1.md); [SCAN-V1.md](SCAN-V1.md)
