# CohortFold Studio 1.0.0-rc.1

Extract the entire archive. In engine/dist/studio open **index.html** in a current Chromium-based
browser, then select Launch offline Studio. Or open ZeroLeak-Studio.html
directly. No server, sign-in, install or network is required. If your browser
does not support the required WASM/WebCrypto features, the affected operation
fails closed; Chromium is tested, other browser engines are not yet validated.

1. Overview: validate and compile the synthetic contract using real Rust WASM.
2. Contract & DAG: select a graph node, edit fields and ordered keys, add
   relations; review/rebind the contract digest after metadata edits; compile
   again. Old plans are invalidated automatically.
3. Pareto Lab: run an exact synthetic scenario, select points or compare two
   candidates; adjust parameters and rerun. Import the provided synthetic
   Phase 4 native report from examples/ for inspection. Applying a feasible
   compatible width changes the draft only.
4. Scan/Evidence: use the demo or select trusted local files; signatures require
   an independently trusted raw 32-byte public key.
5. Artifacts: import a valid raw contract/policy pair or export your draft,
   compiled plan, simulation report and native analysis spec. Treat these as
   private. The workspace does not automatically persist or upload files.

Browser work implements bounded planning/scanning and independent evidence
verification; actual Arrow/Parquet transforms, broader risk analysis, signing
and full semantic replay remain native-only in the source package. Synthetic
simulation does not authorize a release. Imported native report inspection
does not authenticate or replay its source.

Verify the archive inventory via `python verify_package.py` if Python 3 is
installed. The checksum file is not publisher authentication. The raw WASM
is included for inspection; it is already embedded in Studio and not fetched.
Project Apache-2.0, original Rust/third-party and OFL font notices included.
See docs/STUDIO-V1.md and docs/VALIDATION.md for architecture and measured limits.

## Local vault

Open Local vault to save a validated project to an encrypted .zlv file.
Store the digest separately and verify the downloaded file. Add mappings
only with explicit authorization and an existing private release token key.
Never share the key, encrypted mapping or decrypted originals with recipients.
Rotate generates a new copy. Old copies remain usable with their previous
passphrases. The operator guide is docs/VAULT-V1.md. Independent review is
pending. Use synthetic data for evaluation.

## Release history

Select Release history to explore a synthetic panel, compare any two waves,
and inspect the cumulative risk and loss decomposition. Select Inspect report
and choose examples/history-report.json for a native synthetic example.
The browser checks arithmetic only. Verify original releases in the source
package with the native replay command. See docs/HISTORY-V1.md.

## Integrity

From the extracted engine root, use python scripts/verify_package.py --strict before creating files. The Studio builder consumes only local synthetic examples and the bundled runtime. This release candidate is unsigned.
