# CohortFold Studio 1.0.0-rc.2

Extract the entire archive. In engine/dist/studio open **index.html** in a current Chromium-based
browser, then select Launch offline Studio. Or open ZeroLeak-Studio.html
directly. No server, sign-in, install or network is required. If your browser
does not support the required WASM/WebCrypto features, the affected operation
fails closed; Chromium is tested, other browser engines are not yet validated.

## Working in Studio

Open **Jump to** or press Ctrl+K (⌘K on macOS) outside an input to find a
section. Use the arrow keys and Enter to navigate. Escape closes the dialog
or stops playback. Search covers only section names. On narrow screens, Tab and Shift+Tab
bring the focused section into view.

1. **Overview** plays a fixed synthetic example for the 108 people present
   in all four releases. The chart never displays an imported report.
   **Open history** carries over the selected release on the first run.
   A loaded analysis takes precedence. Field policies reflect the current
   draft. Filter by action and select a field to open its editor.
2. **Contract & DAG** highlights the selected table and its immediate
   neighbors when **Highlight connected tables** is enabled. Review and
   rebind the contract digest after metadata changes. Compile again with
   the Rust WASM planner. A successful plan does not execute a release.
3. **Pareto Lab** runs synthetic scenarios. Select a point or a row, choose
   **Set A** or **Set B**, then select **Compare**. The plot shows two
   dimensions. The frontier uses every objective. Only an explicit apply
   action on a compatible feasible candidate changes the draft.
4. **Release history** switches between risk and loss rates and counts of
   people in small groups. With no common members, linked counts are
   undefined. Changing the chart view does not alter the report.
5. **Record scanner** and **Evidence** accept synthetic samples. Signature
   verification requires an independently trusted raw 32-byte public key.
6. **Local vault** clears its inputs and receipt when you leave the section.
7. **Artifacts** imports a raw contract and policy pair or exports the draft,
   plan, simulation report and native analysis spec. Treat those files as
   private. Only the color theme is retained as a browser preference.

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
