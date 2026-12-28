# Phase 6 evaluation protocol

**Scope.** Portable v1, 0.6.0-preview.1. Research protocol and measured
engineering acceptance, not a peer-reviewed security finding. All records,
signatures and corrupted files are synthetic. No real personal data.

## Prespecified acceptance invariants

1. For identical valid-sized contract/policy bytes or scan input, native CLI
   and actual compiled WASM return exactly equal parsed JSON values, including
   structured error/rejection outputs. The profile fixes scan caps at 8 MiB
   and 250,000 records; format, code and engine version are unchanged.
2. WASM has zero host imports, the expected narrow export surface and a
   maximum of exactly 2,048 memory pages. Invalid slot/length/duplicate use
   and repeated execution are refused. Transport v1 validation fails closed.
3. Independently generated Phase 5 golden signatures, signed commitments and
   non-power-of-two tree chunk proofs pass WebCrypto. Wrong pinned keys,
   noncanonical/duplicate wire objects, mismatched context, changed signature,
   manifest, chunk and siblings fail. Even re-signed invalid inventories fail.
4. Browser file URL works with networking disabled; no HTTP(S)/WebSocket
   requests in operation. For a separate **online** same-origin control, the
   CSP blocks window/worker fetch, worker XHR, and worker script import. The
   server must observe no probe, avoiding a CORS/offline confound. Invalid
   messages, stale results, cancelled workers and deadlines do not return
   partial data. Results are text only; raw synthetic canary is excluded.

## Differential design

Fixed parser/adversarial cases + a seeded LCG (seed 20261226) generates
forty scan workloads over CSV, TSV, semicolon, JSONL and text. Fixed cases
include missing/duplicate JSON keys, nested JSON, duplicate headers, ragged
records, malformed quoting, UTF-8 errors, diverse scripts, formulas, numerical
extremes, invalid policies, policy widths, inconsistent relation actions,
reordered/pretty JSON, row/column/record caps. Equality is structural:
JSON object order and pretty whitespace are irrelevant, numbers and all
report fields must agree. Native stdout on successful exit, native stderr on
rejection; separate transport errors are not compared as engine execution.

Independent worker-thread suite uses the exact worker script with Node message
adapter, actual WASM and native WebCrypto. This is separate from actual
Chromium Worker/CSP tests and cannot establish browser-specific isolation.

## Timing method and interpretation

Synthetic CSV generator: name/email/amount, 1,000/10,000/100,000 data rows
plus header, fixed format. Five paired samples per scale with alternating
execution order; all paired outputs compared. Native end-to-end includes
writing the temporary file, process start, scan and JSON parse. WASM timings
include module compile/instantiate, linear-memory copy, scan and JSON parse
in Node 24; V8 and OS caches may be warm. The live Chromium integration also
runs a 100,000-row scan; browser worker timing includes compile/instantiate
and execution, not main-thread input-file read or worker creation. Do not
compare the single browser measurement directly with the Node medians.

Median and all raw samples recorded in benchmarks/portable-parity-results.json.
No claim of universal WASM superiority, a tail-latency SLA, or a formal
resource bound for browser process memory. Shared Linux runner, concurrent
integration activity and one architecture; sampling variability is visible.
No p95/p99 or confidence intervals asserted from five trials. Native streaming
supports a substantially larger input domain; browser results do not assess
large-size native Parquet processing.

## Reproduction

```sh
cargo build --release --locked -p zeroleak-cli
sh scripts/build_portable.sh
node tests/portable/parity.mjs
python -m pip install -r requirements-evidence.txt -r requirements-portable-test.txt
node tests/portable/worker.mjs
python -m playwright install chromium
PYTHONPATH=. python tests/portable/browser.py
```

Use environment variables ZEROLEAK_PARITY_REPORT / ZEROLEAK_WORKER_REPORT and
browser.py --report to record machine-readable results. CHROMIUM can specify
a local tested Chromium executable. The headless integration runner runs
without the OS browser sandbox due to container restrictions; do not disable
the normal browser sandbox in end-user use. These tests assess browser
application-level isolation, not the security of browser internals.

Threat model residuals: malicious browser/OS/extension, compromised build,
architecture-specific timing, crash/swap/file-picker traces, vulnerable browser
implementations, and disclosure in counts/metadata; no verified secure erasure
or formal proof of noninterference. Other browser engines, larger independent
fuzz campaigns, full supply-chain advisory review and external review are
future work and public-release gates.
