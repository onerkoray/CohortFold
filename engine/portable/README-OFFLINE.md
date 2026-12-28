# ZeroLeak Offline | Portable v1

Private research preview 0.6.0-preview.1. Extract the entire archive, then open
`ZeroLeak-Offline.html` in a current Chromium browser. No server or network is
needed. The HTML contains the worker and compiled Rust WASM; the separate WASM
file is included for inspection, not loaded from disk or fetched.

1. Optionally disconnect networking.
2. Verify SHA256SUMS with `python verify_package.py` (Python 3 standard library).
3. Select **Synthetic demo** first; it executes the versioned release planner.
4. Select the operation and the required local files. Run locally.
5. Clear after use. Cancel terminates the dedicated worker.

Public verification requires an independently trusted raw 32-byte Ed25519 public
key. Opening and chunk verification are narrower than complete private integrity
or semantic replay. A signature does not establish truth, anonymity or approval.
Scans emit candidate counts and are not exhaustive redaction. Results may be
sensitive. The browser implements bounded planning/scanning and evidence
verification, not the native Arrow/Parquet release transforms or risk analysis.

Input limits: Rust input 8 MiB each; scans 250,000 records; UI deadline 30 seconds;
128 MiB WASM linear memory. See the source package for the exact protocol, security
model and evaluation. This is not an OS sandbox, secure erasure or certification.
Use in a trusted browser/OS without hostile extensions. Tested in Chromium; other
browser engines are not validated in this checkpoint.

`SHA256SUMS` detects modification relative to this inventory, not publisher identity.
License: Apache-2.0 for project code. Third-party notices are included for the
locked Rust dependency closure and Rust standard library.
