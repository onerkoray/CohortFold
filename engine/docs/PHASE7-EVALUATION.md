# Phase 7 evaluation protocol

## Acceptance hypotheses

H1: genuine local homepage/Studio navigates offline, renders a real model,
can edit/compile/import/export a synthetic contract and policy, and cannot
reuse an old plan after a metadata or rule change.

H2: for the scoped synthetic age-QI and linked order workload, normalized
BigInt objective vectors and finite-grid nondominated sets match the existing
native reference Phase 4 optimizer. No claim of equivalence outside this
profile.

H3: untrusted native reports are not treated as signed/replayed; duplicate
keys, invalid fractions, inconsistent objective metrics and forged
frontier/count are rejected. Internally consistent but forged data is an
acknowledged residual.

H4: the real Chromium UI retains portable no-egress behavior. Offline file
execution, canceled tasks, stale revision gates, size checks and same-origin
online CSP negative controls should fail closed. Native source/record values
must not appear in scan or evidence payloads. The headless container disables
the OS browser sandbox; this measures application-level isolation, not
sandbox effectiveness.

## Reference comparison

tests/studio/parity.py independently generates four deterministic synthetic
cohorts in Python, compares them to the JS generator, writes actual Parquet
tables, runs the existing native Rust-planned Phase 4 Python/PyArrow optimizer
and compares each point's exact objective vector and status. The sets vary
cohort family, seed, row count, width grid, weights and thresholds; include
empty feasible sets and positive Pareto fronts. Compare minimum k, constraint
reasons, query-loss numeric values to 1e-12, exact global objective vector
strings, feasible count and full nondominated set. Compare all candidate IDs
in enumeration order. Four complete native reports are separately inspected.
All data/keys are synthetic; a generated aggregate report fixture is included
for browser tests. No production record or secret is used.

The native execution includes full Arrow transformations and semantic checks;
the Studio algorithm operates only on its synthetic mathematical model.
Measured times are descriptive and not a fair native-vs-browser throughput
comparison. The largest bounded profile is tested separately. No p95,
real-population validation or confidence interval is inferred.

## Integration tests

Playwright Chromium opens the actual packaged file:// homepage and Studio
with offline networking; interacts with controls and real Workers, compares
planner and scan outputs to native gold, mutates a graph, checks compound FK
ordering, rejects cycles and stale plan exports, exercises file import and
downloads, compares simulation and native report inspection, verifies evidence
and negative controls, tests cancellation/reset, dark/light and mobile
viewport. Online loopback sentinel verifies actual CSP fetch/XHR/script block,
not just a connection failure due to offline mode or CORS.

Unit checks exercise graph staging, exact rational arithmetic, constraints,
front ties, parsing, bounds, and mutated objective reports independent of UI.
Previous Rust/Python/portable regression cohorts are rerun. Record raw
machine-readable reports in benchmarks; detailed results in VALIDATION.md.
No third-party audit, browser engine matrix or accessibility certification.
