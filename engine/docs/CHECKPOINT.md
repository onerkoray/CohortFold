# Current software scope

This is the software-only CohortFold 1.0.0-rc.2 distribution. The historical notes below concern earlier versions. For current contents see the root inventory.

# Private source checkpoint

Phase 0 technical groundwork plus Phases 1–3 implementation. Market discovery, trademark and package name clearance, existing source-code overlap review and independent audit remain outstanding. These are publication gates. No repository or website has been published.

The ZIP contains source, Cargo.lock, toolchain pin, synthetic examples, golden outputs and measured benchmark artifacts, JSON Schemas, tests, CI configuration, project specifications, license, and a SHA-256 checksum manifest. It excludes build outputs, .git metadata, local environment files and credentials. No third-party source records or models are included. A complete air-gapped source build needs pre-fetched dependencies; runtime needs no network by design; native release adapter requires preinstalled pinned PyArrow.

For package integrity, run python3 scripts/verify_package.py from the extracted source. SHA256SUMS protects against accidental modification; it does not verify publisher identity.

Phase 4 adds a separate analysis engine at 0.4.0-preview.1; unchanged Rust/release version 0.3.0-preview.1. Synthetic aggregate benchmarks and exact optimization included.

Phase 5 adds evidence v0.5.0-preview.1; previous analysis and Rust/release versions unchanged. Signed commitments, independent verifiers, synthetic benchmark data and protocol schemas included; no signing secrets, user files or published artifacts.

Phase 6 adds a compiled, path-remapped Rust WASM artifact, standalone offline HTML with a per-job worker, browser evidence verifier and native–WASM differential harness. In contrast to previous source-only checkpoints, dist/ deliberately contains the portable binary, HTML and original dependency license notices. Native binaries, credentials, real data and browser binaries remain excluded.

Phase 7 includes the tested standalone homepage and Studio HTML, editor/simulation source, exact native comparison fixtures, original font notices and browser acceptance report. Prior portable WASM and native implementations remain intact. ZIPs do not include browser executables, native binaries, local workspace paths, real data or signing secrets.

Phase 8 includes a private snapshot profile, Studio integration, native
vault commands, framed Rust planner input, independent Node verifier,
synthetic tests and reports. No vault, credential or private mapping is
shipped. The separate standalone Studio embeds WASM and local fonts.

Phase 9 adds native history analysis, offline simulation, a synthetic
report, independent small-panel controls, sensitivity trials and a schema.
The sample embeds aggregate fingerprints only. Generate private inputs and
keys outside the repository to run a fresh replay.

Phase 11 is a private 0.11.0-rc.1 checkpoint. Read HARDENING.md for
the distribution allowlist, clean builds, stress design and open decisions.
