# ZeroLeak

ZeroLeak is the internal engine distributed with CohortFold 1.0.0-rc.1. Preserve these component names when running commands or inspecting protocol versions.

Inspect and plan structured data releases using versioned, deterministic contracts and policies. The eventual goal is to measure privacy risk and analytical utility without uploading records. This is a research-oriented engineering foundation, not an anonymity guarantee.

> Engine baseline: Phase 11 / v0.11.0-rc.1 (Studio v1; portable v0.6.0-preview.1; evidence v0.5.0-preview.1; analysis v0.4.0-preview.1; Rust/release v0.3.0-preview.1). The Rust planner and scanner now support a separate native Python Arrow/Parquet release adapter with actual policy transforms and independent relational verification. No anonymity or release approval is claimed. Do not use it as a privacy or compliance certificate.

## Software review build

Use python scripts/verify_package.py --strict immediately after extraction. Open dist/studio/index.html for the offline tool. This distribution omits the data study, associated downloads and bundled benchmark pane. Retained historical measurements describe their original builds only.

## Phase 9 · release history

Open `dist/studio/index.html` and choose **Release history**. Compare
observable links, conditional risk across a fixed cohort, and a decomposition
of workload loss into source and policy contrasts. Inspect the synthetic
native report in `examples/history-report.json`. The browser checks arithmetic.
Use the native history command for verified Arrow/Parquet analysis and replay.

- [Quick start and measurement definitions](docs/HISTORY-V1.md)
- [Experimental design and sensitivity results](docs/PHASE9-EVALUATION.md)
- [Validation record](docs/VALIDATION-PHASE9.md)

## Phase 8 · encrypted local vault

Open `dist/studio/index.html` and choose **Local vault** in Studio. The
native CLI and browser share a binary authenticated snapshot format for
compiled project metadata, an optional 4 MiB attachment and opt-in mappings.
The browser downloads a new file per update. Protect all copies separately.
Existing release behavior is unchanged. Rebuild the native CLI for plan-stdin.

- [Operator guide and format](docs/VAULT-V1.md)
- [Threat model, reproducibility and references](docs/PHASE8-EVALUATION.md)
- [Current test results](docs/VALIDATION.md)

Use synthetic data pending independent review. Passphrase loss is permanent.
Credential rotation cannot revoke an older backup.

## Phase 7 · Studio

Open `dist/studio/index.html` from the extracted checkpoint, then launch Studio.
The English-only homepage and responsive workbench adapt the OSS portfolio's
palette, interface typography and compact navigation. No runtime network,
account, CDN or application storage is required.

- Review the metadata dashboard, edit tables, fields, policy actions and ordered
  compound PK/FK mappings with a draggable/keyboard-operable dependency graph.
- Explicitly validate and rebind the contract digest; compile through the actual
  Phase 6 Rust WASM. Edits invalidate the old plan, and new cycles are rejected.
- Run exact, synthetic privacy–utility grid search with selectable cohorts,
  thresholds, weights, 2D projection, candidate comparison and explicit draft
  application. Inspect native Phase 4 objective reports without claiming replay.
- Use the original candidate scanner and independent Ed25519/Merkle verification
  in the same local workbench. Import a validated pair atomically and download
  private draft/plan/spec/report artifacts on demand.

```sh
sh scripts/build_portable.sh
python scripts/build_studio.py
node tests/studio/unit.mjs
PYTHONPATH=. python tests/studio/parity.py
PYTHONPATH=. python tests/studio/browser.py
```

See [Studio v1](docs/STUDIO-V1.md), [evaluation](docs/PHASE7-EVALUATION.md) and
[validation record](docs/VALIDATION.md). Actual private Arrow/Parquet processing,
full privacy models and semantic replay remain in the native reference engine.

## Phase 6: offline browser workspace

Open the generated standalone `dist/ZeroLeak-Offline.html` locally. No server,
CDN, WASM fetch, analytics, or application storage is required. Each bounded
job runs in a new dedicated Web Worker. The Rust core and scanner are compiled
directly to WASM, while independent WebCrypto verification supports the Phase
5 public envelope, private opening and chunk proof. The browser never executes
the native Arrow/Parquet release or analysis adapters.

```sh
sh scripts/build_portable.sh
cargo build --release --locked -p zeroleak-cli
node tests/portable/parity.mjs
```

See [Portable v1](docs/PORTABLE-V1.md) and the [validation record](docs/VALIDATION.md)
for exact capabilities, limitations and cross-runtime measurements.

## Quick start

Install Rust via the official toolchain installer; this workspace pins Rust 1.85.1. Run from the repository root:

```sh
cargo test --workspace --locked
cargo run --locked --quiet -p zeroleak-cli -- validate examples/contract.json
cargo run --locked --quiet -p zeroleak-cli -- plan examples/contract.json examples/policy.json
```

The first command verifies the tests. The second checks the contract and emits its fingerprint. The third compiles an explicit release plan with deterministic key components. The sample policy is bound to the exact contract fingerprint. After a deliberate contract change, review all rules and update the binding; never auto-approve schema drift.

To build a local executable:

```sh
cargo build --release --locked -p zeroleak-cli
```

After the initial dependency fetch, builds and runtime work locally using `--offline --locked`. The CLI does not make network requests. A complete air-gapped **source build** requires a pre-populated Cargo cache or a reviewed vendor bundle (not included). Planning inputs are JSON metadata; planning outputs may contain private schema names. Scans consume local files and produce aggregate counts only. Counts can themselves be sensitive.

### Example output (abridged)

```json
{
  "status": "planned_not_executed",
  "key_components": [
    {
      "fields": ["customers.customer_id", "orders.customer_id"],
      "action": {"kind": "pseudonymize", "namespace": "customer"}
    },
    {
      "fields": ["orders.order_id"],
      "action": {"kind": "keep"}
    }
  ]
}
```

The first group shows a planned shared token domain, **not** proof that joins or uniqueness survive actual transformation. Policy classification is declared by the user; scan evidence does not silently modify policies. No pseudonym generation is implemented.

## Phase 2: local record scan

```sh
cargo run --locked --quiet -p zeroleak-cli -- scan jsonl examples/synthetic-scan.jsonl
cargo run --locked --quiet -p zeroleak-cli -- scan csv local-input.csv --max-rows 1000000
```

Explicit formats: CSV, TSV, semicolon-delimited, flat JSON Lines and UTF-8 text. Strict UTF-8 and bounded logical records; failures produce no partial scan report. Numeric JSON identifiers should be encoded as strings to preserve leading zeros and exact large values.

Evidence levels: context, pattern, format, checksum. The strongest evidence per field/category is counted once. Header/key evidence is included separately from value-cell counts; no evidence level proves actual issuance. See the [Phase 2 specification](docs/SCAN-V1.md), [detector profile](docs/DETECTOR-PROFILE-v1.json) and [evaluation protocol](docs/PHASE2-EVALUATION.md).

## Phase 3: actual multi-table release

Install the pinned reference adapter in a local Python environment. Build the version-matched Rust CLI first.

```sh
python -m pip install -r requirements-release.txt
cargo build --release --locked -p zeroleak-cli
python scripts/generate_release_demo.py local-demo --format parquet
python -m zeroleak_release keygen local-release.key
python -m zeroleak_release transform --planner target/release/zeroleak --contract examples/contract.json --policy examples/policy.json --key local-release.key --source local-demo --destination local-output --input-format parquet --output-format arrow
python -m zeroleak_release verify --planner target/release/zeroleak --contract examples/contract.json --policy examples/policy.json --key local-release.key --source local-demo --destination local-output --input-format parquet --output-format arrow
```

The source must contain the contract's customers.parquet and orders.parquet in this example. Output is staged, checked, then renamed; never in-place. The private report contains digests and counts. Both input/output are sensitive; do not distribute the manifest/key. Use a synthetic dataset first. Full format, crypto and trust-boundary specification: [Release v1](docs/RELEASE-V1.md).

```sh
python -m unittest discover -s tests -v
python -m benchmarks.relational_benchmark --orders 100000 1000000
```

## Phase 4: privacy and utility analysis

Use the same generated demo, contract, policy, key and verified release above. The example spec declares an age QI, risk threshold and four weighted queries. Evaluate the existing verified release or search a finite grid of bucket widths without publishing output:

```sh
python -m zeroleak_analysis evaluate --planner target/release/zeroleak --contract examples/contract.json --policy examples/policy.json --key local-release.key --source local-demo --destination local-output --input-format parquet --output-format arrow --spec examples/analysis-spec.json
python -m zeroleak_analysis optimize --planner target/release/zeroleak --contract examples/contract.json --policy examples/policy.json --key local-release.key --source local-demo --input-format parquet --spec examples/analysis-spec.json
python -m benchmarks.privacy_utility_benchmark
```

Report is PRIVATE and not release approval. See [Analysis v1](docs/ANALYSIS-V1.md), [evaluation protocol](docs/PHASE4-EVALUATION.md) and [validation](docs/VALIDATION.md). Analysis uses bounded in-memory Python/PyArrow; the Rust planner and Phase 3 streaming adapter are unchanged.

## Phase 5: signed evidence and independent verification

Install the evidence dependency (the producer also requires requirements-release.txt). With the demo/source, release, policy and analysis spec above:

```sh
python -m pip install -r requirements-evidence.txt
python -m zeroleak_evidence keygen --key-dir local-signing
python -m zeroleak_evidence create --bundle local-evidence --signing-key local-signing/signing.key --planner target/release/zeroleak --contract examples/contract.json --policy examples/policy.json --key local-release.key --source local-demo --destination local-output --input-format parquet --output-format arrow --spec examples/analysis-spec.json
python -m zeroleak_evidence.verify_cli public --envelope local-evidence/public-envelope.json --trusted-key local-signing/signing.pub --required-scope release_and_analysis_replayed
python -m zeroleak_evidence.verify_cli private --bundle local-evidence --trusted-key local-signing/signing.pub --planner target/release/zeroleak --contract examples/contract.json --policy examples/policy.json --source local-demo --destination local-output --spec examples/analysis-spec.json
python -m zeroleak_evidence replay --bundle local-evidence --trusted-key local-signing/signing.pub --planner target/release/zeroleak --contract examples/contract.json --policy examples/policy.json --key local-release.key --source local-demo --destination local-output --spec examples/analysis-spec.json
node scripts/verify-evidence.mjs public --envelope local-evidence/public-envelope.json --trusted-key local-signing/signing.pub
```

Only the public envelope is suitable for separately reviewed disclosure; never publish the private bundle, secret keys, raw hashes, proof witnesses or sensitive metrics. Pin the public key through a trusted external channel. Public verification authenticates an unopened commitment, not privacy or semantic correctness. Use private verification for file integrity and replay for semantic checks. Detached proof commands and cross-language verifier are specified in [Evidence v1](docs/EVIDENCE-V1.md).

```sh
python -m benchmarks.evidence_benchmark
python scripts/verify_evidence_benchmark.py
python scripts/run_evidence_demo.py
```

## Design

- Pure Rust core with no unsafe code in first-party crates; separate thin CLI adapter.
- Strict bounded JSON with unknown field and duplicate key rejection.
- Typed versioned metadata, explicit per-column actions, exact contract binding.
- Stable SHA-256 fingerprints with documented domain separation.
- PK/FK compatibility checks, composite and cyclic relationships, deterministic equivalence classes.
- Fail-closed rules for secrets, unknown classification and undeclared namespaces.
- Fixture and independent oracle; reproducible lockfile, committed toolchain, CI with read-only permissions.
- Native and future WASM boundary kept explicit. The Python/PyArrow adapter is native only; no web app or vault in this milestone.

| Document | Purpose |
| --- | --- |
| [Product scope](docs/PRODUCT.md) | Phase 0 decisions, non-goals, unresolved market validation |
| [Architecture](docs/ARCHITECTURE.md) | Boundaries and future crates |
| [Contract specification](docs/CONTRACT-V1.md) | Data model, hash and diagnostic semantics |
| [Threat model](docs/THREAT-MODEL.md) | Assets, trust boundaries and limitations |
| [Roadmap](docs/ROADMAP.md) | Sequential milestones |
| [Validation](docs/VALIDATION.md) | Measured tests and remaining work |

## Quality gates

```sh
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
python3 scripts/verify_golden.py
python3 scripts/verify_scan.py
```

For an extracted source checkpoint, run `python3 scripts/verify_package.py` before modifying or building files. The checksum manifest detects accidental changes; it is not a signature.

The final quality-gate command verifies the committed synthetic golden plan using an independent Python standard-library oracle and the built CLI. Schemas in `schemas/` describe document shape; semantic validation and strict duplicate rejection are authoritative in Rust.

## License

Apache-2.0 for original source, documentation and synthetic fixtures in this preview. See LICENSE and NOTICE; third-party dependencies retain their own licenses. The project is not published, and the working name has not been cleared. Future paper and benchmark licensing is a separate decision.

No cloud account, telemetry, paid service or external publishing is required.
