# Privacy–utility analysis v1

## Version and trust boundary

Phase 4 package: 0.4.0-preview.1 (analysis engine); Rust planner and Phase 3 release manifest protocol remain 0.3.0-preview.1. No Rust source change or new external dependency. The reference analysis adapter is Python/PyArrow, using exact standard-library rational arithmetic for all comparisons; JSON decimal numbers are presentation approximations, and objective_exact contains exact numerator/denominator strings.

Two commands:
- evaluate: re-execute Phase 3 verification against the original source, contract, policy, key and release directory, check file hashes, then measure the exact source and output. Manifest tampering fails closed.
- optimize: validate every candidate override against the Rust planner, simulate the actual Phase 3 Arrow transformations in local memory, independently verify exact typed tuple PK uniqueness and FK membership (including compound keys, nullable MATCH FULL semantics), evaluate the declared profiles/workload, retain only feasible Pareto points. No candidate is written as a release or approved. Apply a chosen override through Phase 3 and evaluate the actual output separately.

Both require trusted paths/OS/runtime, check source and metadata digests again before returning. No assurance against concurrent adversarial ABA changes, secret key compromise, malicious native Arrow decoders or side channels. No networking integration. Inputs and reports are private. Report emits no record values, equivalence-class keys, group labels or examples; counts/metric values and hashes may still disclose information. No DP guarantees.

## Declared risk model

An explicitly declared table, one row per modeled unit, and 1–16 attacker-known exact quasi-identifier (QI) values per profile. QIs may include public fields and visible identifiers; do not omit relevant auxiliary data. NULL is an explicit released QI category, not an omitted record. Multiple profiles represent alternative attacker knowledge; not a joint or worst-world guarantee. The models are conditional on known inclusion and uniform guessing within each exact-match class. They do not estimate real-world population probabilities, membership, cross-release linkage, background knowledge or inference using external sources. Person-level interpretation requires one row per person.

For equivalence class C, size n_C, total N, number of classes G:
- k_min = min_C n_C.
- unique_fraction = singleton row count / N.
- below_k_fraction = count of rows in classes smaller than declared k / N.
- mean_match_risk = G/N = (sum_C n_C/n_C)/N.
- max_match_risk = 1/k_min.
- distinct-l = minimum number of distinct non-null sensitive values per class. Report sensitive null fraction and maximum conditional attribute-category probability (including null). This implements distinct l-diversity, not entropy or recursive diversity.
- categorical t = max_C TV(P_C,P), TV = 1/2 * sum_v |P_C(v)-P(v)|; implemented as 1 minus overlap. NULL included as category.
- ordered t = max_C normalized W1(P_C,P). For sorted distinct numeric support x_i, W1 = sum_i |CDF_C(x_i)-CDF(x_i)|*(x_(i+1)-x_i), divided by global observed range. Constant support gives zero. NULL ordered sensitive value makes profile unknown; support capped at 256 and class/support products at 1,000,000. Global distribution is that of the analyzed source **or release**, not external population. Both variants use explicit distances and do not implement semantic taxonomies.

A profile optionally declares a sensitive attribute, distinct from QIs, and explicit min_l/max_t thresholds. To keep those comparisons interpretable the attribute must use a keep rule; fields classified as secret or unknown are forbidden analysis dimensions. For hidden/altered sensitive attributes, an alternate disclosure model is needed; we do not label constant redaction as t=0 protection.

Empty populations and dropped required fields yield unknown. Unknown risk or utility cannot satisfy constraints or become Pareto-optimal. Small k, homogeneous sensitive groups and repeated records can still be dangerous even if other metrics look favorable. k/l/t are descriptive constraints for the selected model, not approval or legal compliance.

## Analytic utility

Versioned workload of 1–32 weighted queries. No arbitrary SQL or code execution. COUNT rows, SUM and MEAN of int64/decimal128 values, optional grouping by qualified fields. Direct declared child→parent FK inner join, one relation/query, no self-join/multi-hop. All fully null FK tuples are omitted from inner joins. Exact typed group matching; no alignment of transformed group labels. COUNT includes all matching rows, SUM and MEAN ignore null measures; undefined all-null/empty SUM/MEAN yields unknown. Missing group values are treated as zero when comparing aggregate vectors (documented convention, not SQL semantics).

For aggregate vectors a,b over the union of group keys:
L(a,b) = sum_g |a_g-b_g| / sum_g (|a_g|+|b_g|), with zero denominator and numerator mapped to 0. Bounded symmetric normalized L1 error, not MAPE; signed or zero totals are handled. For grouped COUNT additionally report total variation of normalized histograms (undefined if either total is zero). Group-support Jaccard (intersection/union; empty/empty=1) detects label disappearance even for zero-valued groups. The optimizer minimizes an explicitly weighted mean of L across the declared workload; Jaccard and histogram TV are descriptive. Missing/undefined queries yield unknown aggregate loss, not silently renormalized weights. No universal utility measure.

## Exact finite-grid optimization

1–4 non-key integer QI axes, each with 2..i64::MAX bucket widths. Maximum 64 Cartesian-product candidates, 2 million rows × candidates work budget. Candidate policy retains all other actions and the exact original contract binding. Source/target relationships are checked; bucket overflow and other data-dependent rejections are unknown/infeasible. No auto selected policy.

A point is feasible iff every profile satisfies min_k and (if specified) min_l/max_t, and weighted utility loss is no greater than declared max_utility_loss. For each profile minimize mean match risk, max match risk and optional max_t; minimize weighted utility loss as final objective. Dominance: all objectives <= and at least one <. Exact Fraction arithmetic; no epsilon, global scalar score or arbitrary tie-break. Equal objective vectors remain nondominated. Exhaustive all-pairs O(C^2 D), which is complete only **within the declared finite grid** and under the declared threat/workload model. No claim of global optimality beyond the grid. Candidate IDs deterministic from lexicographically sorted widths in axis order.

## Resource and safety limits

Analysis is a bounded in-memory reference stage: 100,000 total records across all tables, 2,000,000 cells, 64 MiB Arrow logical data per side; native/Python allocation can exceed those figures. 100,000 observed groups, 256 ordered sensitive support, 16 profiles, 32 queries, 64 candidate policies. These are application limits not OS quotas; no full million-row Phase 4 analysis or hostile-decompression sandbox. Phase 3 remains the large-file streaming transform. Runtime depends on profiles, queries and cardinality; exact fractions can be costly. Native Rust analysis, external-memory grouping and search beyond the finite grid are research/engineering extensions.
