# Phase 9 experimental protocol

## Research questions

Can a constant token scope make records directly linkable even when the QI
partition is unchanged? Can different QI partitions yield smaller classes
under a known longitudinal trajectory? Does a shift in workload loss persist
when holding the first policy constant? The protocol distinguishes label
matching, conditional composition and workload utility. See
[definitions and assumptions](HISTORY-V1.md).

Ganta, Kasiviswanathan and Smith, [Composition Attacks and Auxiliary
Information in Data Privacy](https://arxiv.org/abs/0803.0032), motivate
considering multiple releases jointly. Xiao and Tao, [m-Invariance:
Towards Privacy Preserving Re-publication of Dynamic Datasets](https://www.cse.cuhk.edu.hk/~taoyf/paper/sigmod07.pdf),
motivate accounting for changes of membership. This project measures
conditional diagnostics. It does not implement m-invariance, establish
a new formal guarantee or reproduce either paper's empirical results.

## Prespecified checks in the executable protocol

1. Compare five deterministic retail scenarios. Generate
   source tables independently in Python, produce actual releases using
   Phase 3, verify them, and compare the entire exact metrics tree with
   the JS implementation. Compare all waves, all pairs, every workload
   query, each counterfactual and null. Scope changes use real keyed tokens
   natively and abstract scoped labels in Studio. The generator reverses
   alternate files to rule out cross-wave alignment by row position.
2. Check clean negative controls. Repeated partitions give zero excess,
   a constant label gives mean 1/N and disjoint waves give undefined
   common-cohort risk. With 4 units and partitions aabb and abab, both
   single waves satisfy k=2 while their joint partition has four singletons.
3. Generate 200 small panels using seeds 0–199. Compare the incremental
   partition algorithm to explicit candidate sets for each person in every
   prefix. Compare frequency-based link counts to enumerated row pairs.
   Include missing QI labels and two-component keys. For 200 additional
   random interval comparisons, enumerate all integer points in each pair
   of buckets, including negative endpoints, to check binary search counts.
4. Evaluate 2 replacement rates × 2 drift factors × 2 grids × 60 phases.
   The age generator is 20 + ((37i + seed) modulo 60) + j × drift × (1 + i modulo 3)
   for unit i, zero-based wave j. IDs range from j × shift through that
   start plus N−1. Each unit contributes one order of 100 + ((79i + 13seed
   + 31j) modulo 5000) cents. This deliberately stylized drift tests
   changing groups. It is not a demographic aging model. The interval test
   allows a maximum of three times the drift factor per step. Count, mean
   age, total cents and joined grouped totals have weights 1,2,1,2.
   The repeat control holds age and key scope fixed. Order totals can vary.
5. Retain all 480 exact excess values, composition counts and singleton
   counts in seed order. Seeds cover one complete modular cycle. They are
   dependent deterministic perturbations. Report range and median without
   population confidence intervals, significance tests or extrapolation.
6. Reject corrupted release files, inconsistent reports, path traversal,
   unacknowledged PK stability, illegal chronology, unsupported fields and
   excessive release counts. Confirm private output creation, no overwrite
   and exact semantic replay. Verify the actual offline Chromium app, worker
   cancellation, stale output invalidation, invalid JSON and mobile layout.

## Results of the sensitivity grid

Each entry is median additional conditional mean risk, in percentage points
over the strongest separate wave on the same cohort. Four waves, 120 units
per wave. Fixed widths are 12 years. Varying widths are 12, 9, 15 and 8.

| Replacements per wave | Drift factor | Fixed widths | Varying widths |
|---:|---:|---:|---:|
| 0 | 0 | 0.00 | 6.67 |
| 0 | 2 | 16.67 | 17.50 |
| 5 | 0 | 0.00 | 7.62 |
| 5 | 2 | 19.05 | 20.00 |

The no-drift fixed-width control gives zero excess even with turnover.
Differences across replacement settings also reflect selection into the
complete panel. The grid cannot identify causal effects of changing
membership. The number of periods, QIs and workload are deliberately small.
The oracle shares inputs and the project authorship. It supplies algorithmic
cross-checks, with no external audit implied.

## Reproduction

Follow the native build instructions in HISTORY-V1.md. Add the pinned
Playwright test dependency and a Chromium executable. From the source root
run the following without Python optimization.

```sh
python -m pip install -r requirements-portable-test.txt
python -m playwright install chromium
python scripts/build_studio.py
PYTHONPATH=. python tests/history/evaluation.py --report /tmp/history-evaluation.json
PYTHONPATH=. python tests/history/browser.py --report /tmp/history-browser.json
```

The packaged [evaluation JSON](../benchmarks/history-evaluation.json)
contains the exact control outcomes, times, scenarios, oracle counts and
sensitivity rows. In each seeds array the three columns are excess,
composition_below_k and singletons. Timing samples use Python perf_counter
around summarize only on in-memory waves without interval matching,
I/O, transformation, Rust validation or query computation. Three trials
per size on a shared Linux host. No latency bound or scaling claim.
