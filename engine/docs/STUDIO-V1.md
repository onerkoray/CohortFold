# Studio v1: local release workbench

Checkpoint 0.7.0-preview.1. The original Rust planner/release API (0.3.0),
native analysis (0.4.0), evidence (0.5.0), and portable runtime (0.6.0)
remain their existing preview protocol versions. The binary is unchanged.
No publication, actual private release, or approval is performed here.

## User workflow and boundaries

| Section | Real behavior |
|---|---|
| Overview | Live table/relation/rule coverage and planner revision state |
| Contract & DAG | Edit metadata, table/field/PK/FK and explicit policy rules; digest review and actual WASM planner |
| Pareto Lab | Deterministic synthetic profile, exact dominance, candidate projection and comparison; native report consistency inspection |
| Record scanner | Phase 6 bounded Rust candidate counts, five formats |
| Evidence | Phase 5 WebCrypto pinned Ed25519, private commitment opening and Merkle chunk proof |
| Artifacts | Atomic raw contract+policy validation/import; explicit private JSON downloads |

Homepage is a separate static local entry point. The single-file Studio
embeds all CSS, scripts, fonts, WASM, synthetic golden inputs and test public
envelope/key. No service worker, server, CDN, analytics or automatic
storage of records. The RC1 interface remembers an explicit light or dark theme preference where available. Each operation runs in a new dedicated Blob Worker
with a 30-second deadline, bounded transferable inputs, job ID, cancellation
and result checks. Rendering uses DOM text/attributes, not user HTML.
The main thread owns UI and metadata edits only. The original portable
cryptographic and Rust bridge code is embedded without modification.
CSP permits hashed inline JS/CSS, WASM compilation, local Blob workers and
embedded data fonts; blocks network connections and external scripts.
Downloads are explicit browser actions and private. No secure-erasure or
host security guarantee; browser, OS, extensions and provenance remain trusted.

## Graph and revision semantics

The metadata graph has directed child FK → parent PK edges; graph rank
places parents before children, independent of layout dragging. Mouse drag,
zoom, reset/fit and keyboard selection/repositioning change UI layout only.
The table inspector creates/deletes tables and fields; edits type, nullable,
declared sensitivity, PK membership and the five native policy actions
(keep, drop, redact, pseudonymize with namespace, bucket with width).
PK order is the order in which fields are added; compound relation mapping
uses that exact order and the corresponding compatible child field types.
Removing a field/table removes linked relations and obsolete policy rules;
undo restores the prior draft. New metadata is unmapped/unknown until the
user explicitly classifies it. Existing identifiers are not silently renamed.

Studio profile: 24 tables, 48 fields/table, 64 relations, 32 undo snapshots;
ASCII 1–64 identifiers excluding reserved JS object names; JS safe-integer
bucket widths >=2. Native contract format supports a larger domain. New
cycles are rejected transactionally. Native can represent cycles, so a
valid cyclic pair can be imported and labeled a cyclic graph rather than
misrepresented as a DAG; remove a cycle before adding further edges.

A metadata edit marks binding stale, clears the last compiled plan, and
requires explicit review of the new Rust-computed fingerprint. Rule-only
edits retain binding but clear the plan. Compile runs actual Rust WASM
against the current bytes and the policy; no JS policy authorizes a plan.
Only a successful result for the exact current revision permits plan export.
Undo/redo restores draft metadata and binding state, never stale approval.
Pair import validates the raw documents with the strict Rust parser and
planner before JSON parsing/editability checks and atomic replacement;
old private draft history and results are cleared. New session epoch and
revision checks prevent delayed results from restoring old state. File
inputs are capped at Phase 6 limits.

## Synthetic exact profile

Browser simulation is deliberately narrower than native Phase 4. It
generates synthetic customers and linked orders using a documented seeded
integer generator: 3 cohort families (balanced, clustered, sparse), 20–1,200
customers and exactly 3 orders/customer; 1 age QI; 4 workload queries:
customer count, mean age, total order amount, and joined sum by customer age.
The only transform simulated is floor(age/width)*width. Widths 2–60,
1–16 distinct grid points, 1–100 minimum k, utility threshold in 1 basis
point increments (0–100%), four integer weights 1–10. No actual user records
are read by the simulator. All simulated values are integer generation.

For exact-match equivalence classes, N rows, G groups, minimum size k:
mean conditional match risk G/N and max risk 1/k. Below-k and unique
fractions are also provided. Workload error is Phase 4's symmetric
normalized L1 loss over the union of group keys; absent groups contribute
zero; weighted mean across the explicit workload. No floating point in
feasibility or dominance: normalized BigInt rational arithmetic, three
objectives to minimize (mean risk, maximum risk, weighted loss). A feasible
point satisfies the declared minimum k and max loss. Strict component-wise
Pareto dominance evaluates all three objectives, preserves equal objective
ties, excludes infeasible points, and enumerates only the supplied grid.
No claim of a global optimum or population re-identification probability.
The scatter displays a 2D projection; relative maximum risk remains visible
in the table/inspector. The simulation report includes exact fractions,
seed, params, constraints, query loss and output status.

Applying a feasible synthetic width is explicit, only for the identical
demonstration contract and matching non-age policy rules; changing settings
invalidates the apply control until simulation reruns. It changes a draft rule
only, not a release or artifact transformation. Any chart point can be
examined; there is no automated selection/authorization. Exported spec is
native Phase 4 JSON for the specific synthetic profile, not evidence about
another dataset. The simulator and native full optimizer have different
capabilities; actual Arrow/Parquet transforms, multiple QIs/profiles,
sensitive attribute l/t metrics, null handling and full semantic replay
remain native-only.

## Native report inspection

A local Phase 4 optimize JSON report (max 4 MiB) enters a dedicated worker.
A bounded strict parser refuses duplicate keys, nonfinite numbers and
excessive depth/nodes. The inspector enforces projected objective ordering,
canonical bounded exact rational vectors [0,1], candidate identity, known
status, reported feasibility consistency, first-profile min-k and matching
reported metrics. Recomputes the all-objective nondominated set and checks
the reported count/frontier. Up to 64 candidates and 49 objectives;
exact fractions up to 120 digits per component, canonical. Unknown points
do not plot; the first-profile mean/max set and the final utility objective
are projected, all objectives remain in the exact vector. A forged but
internally consistent report can pass. This is a report-consistency
inspection, not signature validation, source provenance, native semantic
replay or privacy approval. Use native Phase 5 verifier for those boundaries.

## Portfolio design and licenses

Studio uses matching dark #0b0d10, panels #14171d, indigo #7d93f0 and
light palette (#fff / #f7f8fa / #2b47b5), compact 56 px bar, Inter/JetBrains
Mono, 8–10 px radii and restrained state colors. UI is independently
implemented for ZeroLeak's workflow, not a copy of unrelated applications.
Home is dark by default; Studio supports a session-only light/dark switch,
responsive layouts, keyboard graph controls, labeled form fields and textual
candidate inventory. No formal WCAG or assistive-technology certification.

The package includes unmodified Inter and JetBrains Mono WOFF2 fonts. Original SIL OFL 1.1 notices from
https://github.com/rsms/inter/blob/master/LICENSE.txt and
https://github.com/JetBrains/JetBrainsMono/blob/master/OFL.txt are included.
No runtime font requests; non-Latin glyphs can use system fallback.
Project code remains Apache-2.0; Rust dependency and font notices accompany
the artifact. Not an independent legal, supply-chain or security audit.

## Rebuild and test

```sh
cargo build --release --locked -p zeroleak-cli
sh scripts/build_portable.sh
python scripts/build_studio.py
python -m pip install -r requirements-release.txt -r requirements-evidence.txt -r requirements-portable-test.txt
PYTHONPATH=. python tests/studio/parity.py
node tests/studio/unit.mjs
python -m playwright install chromium
PYTHONPATH=. python tests/studio/browser.py
```

Once locked Rust dependencies/toolchain are cached, the build needs no
network; Studio assembly consumes the compiled reusable WASM and local
source/fonts. The private checkpoint includes both tested HTML files,
original notices and package SHA-256 inventory.
Hash inventory detects changes relative to it, not publisher authenticity.

## Phase 8 extension

Local vault is the seventh pane. The [operator guide](VAULT-V1.md) covers
explicit encrypted downloads, project restore, attachment extraction and
selective reveal. Restored metadata remains editable until reset. Vault
secrets are requested per operation. Mappings are never added to draft JSON.

## Phase 9 extension

Release history is the eighth pane. It runs a separate bounded synthetic
scenario and checks private native reports locally. See [HISTORY-V1](HISTORY-V1.md).

