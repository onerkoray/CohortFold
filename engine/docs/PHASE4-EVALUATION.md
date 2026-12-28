# Phase 4 reproducibility protocol

## Literature and methodological scope

- Sweeney (2002), k-Anonymity: A Model for Protecting Privacy: https://dataprivacylab.org/dataprivacy/projects/kanonymity/kanonymity.html
- Machanavajjhala et al. (2007), l-Diversity: Privacy Beyond k-Anonymity, ACM TKDD, DOI 10.1145/1217299.1217302.
- Li, Li & Venkatasubramanian (2007), t-Closeness: Privacy Beyond k-Anonymity and l-Diversity: https://www.cs.purdue.edu/homes/ninghui/papers/t_closeness_icde07.pdf
- NIST SP 800-188 (2023), De-Identifying Government Datasets: Techniques and Governance: https://csrc.nist.gov/pubs/sp/800/188/final

These motivate model-specific risk and meaningful analytical utility; this implementation is not a new proof of any privacy model nor a NIST certification. The research contribution sought is the union of contract-bound relational transformations, explicitly scoped threat models, join-aware workloads and auditable exact finite-grid optimization. Novelty and comparative superiority require literature review and external benchmark baselines before paper submission.

## Hypotheses

H1: all reported frontier points satisfy declared constraints and are nondominated among all feasible candidates; test independent enumeration and tie/unknown handling.
H2: coarsening the modeled QIs can lower conditional exact-match risk but may worsen grouped analytical workload utility; nonnested buckets need not be monotonic.
H3: a within-class uniform-guess simulation over synthetic known-inclusion individuals agrees in expectation with G/N. Not a real reidentification attack or empirical population estimate.
H4: query-weighting, sensitive attribute and QI choice affect feasibility; the frontier should expose trade-offs rather than choose a universal policy.

## Fixed experiment

Generated fictitious customer/order data, six synthetic region labels (East Asia, South Asia, Southern Africa, Europe, Latin America, North America). Labels carry no demographic or socioeconomic inference; all distributions synthetic. Each customer has two orders. 2,000 customers with seeds 101,202,303 and 10,000 customers with seed 101. Grid: age widths 5,10,20,40 and income index widths 5,10,20 (12 candidates per run). Two risk profiles use the same declared QIs (age, income index, region), one categorical sensitive segment and one ordered score. Thresholds k>=2, distinct-l>=2, max-t<=0.70, weighted loss<=0.75. Six workloads: count, two numeric means, regional join sum, age join sum, income histogram. Explicit weights 1,2,2,2,3,2. These are demonstration thresholds not release recommendations.

Each candidate receives 20,000 independently generated conditional uniform guesses of synthetic row identity: select a synthetic target uniformly with replacement, then pick uniformly among its matching class. Compare the simulated rate and descriptive conditional Wilson interval with independently counted G/N. No actual records, true identities, externally sourced linkage or sensitive data. Report only counts. Intervals are conditional on the generated table and model, not independent dataset sampling coverage or inference about populations. Four runs, 48 candidate evaluations, 960,000 conditional guesses. One timed optimizer process per seed/size, no cache flush, concurrent local checks may affect observed time. Linux wait4 peak process RSS. Run starts after generation; full candidate validation, transformations, relationship checks and analysis included. Time and RSS are exploratory, not general large-data guarantees.

## Reproduce

Build the unchanged version-matched Rust planner (0.3.0-preview.1) and install requirements-release.txt; from root:
```sh
cargo build --release --locked -p zeroleak-cli
python -m benchmarks.privacy_utility_benchmark
python -m unittest discover -s tests -v
```

On Windows use the corresponding executable; benchmark wait4 requires Linux. The ZIP contains source and synthetic aggregate results; not actual input datasets, binaries or keys.

Next research controls: independent held-out generator families, repeated time trials and hardware characterization, real licensed benchmark datasets subject to authorization, baseline ARX/sdcMicro comparisons, multiple release linkage, sensitivity to attacker QIs and risk thresholds, statistical confidence at dataset level, group disparity. No real-world privacy claims from this study.

A second timed run of the same final analysis on the same four seed/size combinations is retained as timing-repeat.json (full filename privacy-utility-timing-repeat.json). Output frontiers and feasibility counts agree; timing remains exploratory. The final full result stores per-profile and per-query aggregates. Run python scripts/verify_privacy_benchmark.py to check constraints, exact dominance, weighted losses, model identities and conditional simulation consistency without importing the engine.
