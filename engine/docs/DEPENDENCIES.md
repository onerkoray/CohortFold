# Dependency inventory

Locked Cargo registry packages, including build and target dependencies. Declared licenses are not an independent legal or vulnerability audit.

| Package | Version | Declared license |
| --- | --- | --- |
| aho-corasick | 1.1.5 | Unlicense OR MIT |
| block-buffer | 0.10.4 | MIT OR Apache-2.0 |
| cfg-if | 1.0.5 | MIT OR Apache-2.0 |
| cpufeatures | 0.2.17 | MIT OR Apache-2.0 |
| crypto-common | 0.1.7 | MIT OR Apache-2.0 |
| digest | 0.10.7 | MIT OR Apache-2.0 |
| generic-array | 0.14.7 | MIT |
| itoa | 1.0.19 | MIT OR Apache-2.0 |
| libc | 0.2.192 | MIT OR Apache-2.0 |
| memchr | 2.8.4 | Unlicense OR MIT |
| proc-macro2 | 1.0.109 | MIT OR Apache-2.0 |
| quote | 1.0.47 | MIT OR Apache-2.0 |
| regex | 1.13.2 | MIT OR Apache-2.0 |
| regex-automata | 0.4.19 | MIT OR Apache-2.0 |
| regex-syntax | 0.8.12 | MIT OR Apache-2.0 |
| serde | 1.0.230 | MIT OR Apache-2.0 |
| serde_core | 1.0.230 | MIT OR Apache-2.0 |
| serde_derive | 1.0.230 | MIT OR Apache-2.0 |
| serde_json | 1.0.157 | MIT OR Apache-2.0 |
| sha2 | 0.10.9 | MIT OR Apache-2.0 |
| syn | 3.0.10 | MIT OR Apache-2.0 |
| tinyvec | 1.13.3 | Zlib OR Apache-2.0 OR MIT |
| typenum | 1.20.1 | MIT OR Apache-2.0 |
| unicode-ident | 1.0.27 | (MIT OR Apache-2.0) AND Unicode-3.0 |
| unicode-normalization | 0.1.26 | (MIT OR Apache-2.0) AND Unicode-3.0 |
| version_check | 0.9.5 | MIT/Apache-2.0 |
| zmij | 1.0.23 | MIT |

27 registry packages. No third-party dataset/model. See HARDENING.md for the Phase 11 advisory snapshot and its limitations.

Phase 3 additionally uses separately installed PyArrow 25.0.1 (Apache-2.0) with bundled native library dependencies; review distribution notices and runtime provenance before publication. CPython and SQLite are platform-provided. No Python wheels/binaries are included.

Phase 5 runtime measured: cryptography 50.0.0 (Apache-2.0 OR BSD-3-Clause), cffi 2.1.1 (MIT-0), pycparser 3.0 (BSD-3-Clause); package metadata declarations, not independent legal/advisory audit. Node verifier uses built-ins only. Pin of direct cryptography package is not a complete transitive reproducible Python lock; review wheels/OpenSSL provenance and advisories before publication.

Phase 6 adds no registry Rust dependency and no JavaScript runtime package; it bundles the actual Rust WASM and browser-native WebCrypto verification code. The offline package includes original license notices from all 27 locked registry crates and Rust 1.85.1. Playwright 1.62.0 is a development-only pinned direct test dependency (Apache-2.0); Chromium is separately obtained, not redistributed. This is a notice inventory, not an advisory or legal clearance.

Phase 7 adds no Rust, Python or JavaScript runtime dependencies. Studio embeds the portfolio’s Latin Inter variable font and JetBrains Mono variable font (SIL OFL 1.1; original upstream notices included). Local font assets, not a CDN; Unicode display outside the Latin subset uses the installed system fallback. Font origin and scope in STUDIO-V1.md.

Phase 8 uses the existing native cryptography and PyArrow requirements, the
browser's WebCrypto implementation, and built-in Node cryptography. No extra
registry or JavaScript runtime dependency. Native dependencies are installed
separately. The new CLI framing uses Rust standard library I/O.

Phase 9 reuses the native release, evidence and portable test requirements.
The history CLI uses the vault's private writer. No new runtime package.

The historical development lock is preserved, including unused optional spreadsheet tooling.

The Phase 11 Linux Python 3.12 environment is pinned with hashes in
requirements-linux-py312.lock. The complete nine-wheel and 27-crate
inventory is in benchmarks/hardening/dependencies.json. The two font
binaries, font notices and compiler and crate notices are hashed there.
See [audit boundaries](HARDENING.md). No third-party wheels are bundled.
