# Cross-release analysis v1

This private, retrospective analysis compares 2–12 dated releases. It requires
a shared contract and a trusted owner who can attest to a stable, non-recycled
source primary key for the modeled unit. The owner authorizes local access to
originals, release outputs and token keys. No public matching service, person
lookup or joined row export is provided.

## Quick start

The source archive includes a generator and a synthetic aggregate example.
Start from the extracted root with a Rust toolchain and isolated Python
environment. Use a new private directory outside the project.

```sh
python -m pip install -r requirements-release.txt -r requirements-evidence.txt
cargo build --release --locked -p zeroleak-cli
umask 077
Z=target/release/zeroleak
D=../private-zero-history
PYTHONPATH=. python tests/history/fixtures.py --directory "$D" --planner "$Z"
python -m zeroleak_history --manifest "$D/history.json" --planner "$Z" --out "$D/report.private.json"
python -m zeroleak_history --manifest "$D/history.json" --planner "$Z" --replay "$D/report.private.json"
```

The generator uses a fresh token key and real alternating Arrow IPC and
Parquet files, reversing row order across waves. Exact metrics are
reproducible. File digests differ with key material and writer versions.
Use the report produced by the same run for replay. The output is created
with private permissions and no overwrite via the Phase 8 commit helper.
Use a filesystem supporting hard links. A private JSON report is plaintext.
Keep it separate from public releases. Only the included synthetic example
is intended for sharing.

In Studio open Release history. Run the built-in example, select a release,
compare a pair and inspect the included examples/history-report.json file.
Studio accepts native reports up to 2 MiB. It checks arithmetic, shape and
bounds without receiving the source or keys. Inspection exports carry a
different status. The CLI replay accepts the original native report. The
simulation and inspection exports are separate records of the UI session.

## Input contract

See schemas/history-manifest-v1.schema.json and the generated history.json.
Each date is an ordered ISO calendar date. Repeating a policy or token scope
is allowed. Each wave specifies a source directory, transformed destination
including its private manifest, input/output formats, release policy and key.
Paths must be relative to the trusted manifest directory. Traversal and
symlink components are rejected. Never open untrusted manifests. Do not
mutate files during analysis. All waves use a shared Phase 4 spec with one
risk profile and a common weighted workload. Search axes are ignored after
validation. The primary key may be composite. Selected QIs must be declared
quasi-identifiers outside the primary key with keep, bucket or redact rules.
A dropped QI is rejected. The optional current sensitive field must be
retained and outside the unit key. Phase 4 thresholds for l and t are not
enforced by this diagnostic. Use Phase 4 for single-release constraints.

The native engine validates contract and policy in Rust. It checks bounded
table schemas, hashes before and after reading, invokes Phase 3 independent
row-by-row and relational verification, and compares the private manifest.
Alignment of source and released rows within one wave is accepted only after
that verification. Across waves the source PK provides ground truth.
Dates and stability are owner assertions. The software cannot detect silent
identifier recycling. Code assumes the same units, schema semantics and
query meanings throughout. Never align different releases by row number.

## Three separate measurements

### 1. Observable pairwise linkability

For each unordered wave pair the report gives intersection size, arrivals,
departures and Jaccard overlap. Compare released PK equality and exact QI
tuple equality separately. Null is an observable label for exact comparisons.
Matching a bucket's lower-bound label across different widths can be misleading.
The report flags different rule encodings. The primary-key result measures
the complete tuple and can miss reuse of a component of a compound key.

Each rule produces a set C of candidate pairs across the entire two waves.
Let T contain one true pair per common source identity. Report |C|, |C∩T|,
false pairs, precision |C∩T|/|C| and recall |C∩T|/|T|. Repeat for mutually
unique candidates whose two endpoint degrees are both one. Empty denominators
are null. Non-overlapping people can create false pairs. No one-to-one
assignment, fuzzy matching, similarity scoring or population inference.

An optional integer max_change_per_wave enables the interval rule for one
non-null integer QI with keep (width 1) or bucket. For wave gap g let d be
g times that nonnegative bound. A bucket starting at x with width w denotes
[x, x+w−1]. A second bucket starting at y with width v is compatible when
x−d−v+1 ≤ y ≤ x+w−1+d. The model uses wave steps, irrespective of dates.
It permits either direction of change. Precision and recall depend on the
chosen bound. The native implementation sorts starts and uses binary searches
in both directions. It never materializes the candidate cross product.
Equality uses frequency tables. The Studio simulation uses synthetic token
scope labels and counts compatible group pairs by enumeration.

### 2. Conditional history risk

Freeze the intersection U of all wave populations, N=|U|. This conditions
even early waves on future presence and creates survivor selection. Reports
are retrospective. Recomputing with an additional release can change U and
all previous values. Compare full-wave, fixed-cohort single-wave and linked
prefix results separately. The last measure assumes that the observer can
associate a person's QI trajectory across the observed prefix. Pairwise
matching effectiveness does not enter this conditional calculation.

For the released QI tuple Q at wave j, the prefix class of a unit is given
by (Q1,…,Qj). Within a class of size s, assume known inclusion and uniform
guessing. Mean risk equals the number of nonempty classes divided by N.
Maximum risk equals 1/minimum class size. The native code refines class
indices incrementally in memory. Each additional tuple can only split
classes on the same fixed cohort. Mean and maximum therefore cannot decrease.
A repeated identical partition contributes zero increment. No summation
of per-wave probabilities is used.

* increment is the change from the preceding prefix, zero at the first wave.
* excess is the prefix mean minus the largest single-wave mean so far on U.
* newly_unique counts transitions from a non-singleton to a singleton.
* below_k counts people in prefix classes smaller than the specified k.
* composition_below_k counts the subset that meet k in every separate wave
  up to that point on U. This isolates the effect of joining observations.
* hidden_below_k applies that last eligibility test on the entire population
  of each release. It can also include effects of restricting membership.
* With a retained current sensitive field, the engine also reports minimum
  distinct values and empirical modal success (sum of largest per-class
  frequencies divided by N) for fixed and linked partitions. Missing current
  sensitive values make both attribute summaries unknown. Categorical
  concentration is an in-sample diagnostic. No stable-attribute assumption.

If U is empty all fixed and prefix risk fields are null. Pairwise results
and each wave's workload remain available. This distinction matters when
every adjacent pair overlaps but no unit appears throughout.

### 3. Workload drift and decomposition

For source vector A and released vector B, Phase 4 loss is the sum of
absolute differences divided by the sum of absolute magnitudes over the union
of groups. Absent groups contribute zero. Two all-zero vectors have zero
loss. Count, sum, mean and direct relational joins use the same workload
and positive weights at every date. A missing required field or undefined
aggregate propagates null for the affected loss and dependent changes.
No renormalization over surviving queries. Arithmetic uses exact rational
values encoded as strings. Query vectors follow the supplied workload order.

Let L(j,p) denote weighted loss relative to wave j's own source after
applying policy p. Actual loss uses the verified output. Frozen loss applies
the first policy to the current source in memory, using the current wave's
token key. The weighted change from baseline is exactly

    L(j,pj) − L(1,p1)
      = [L(j,p1) − L(1,p1)] + [L(j,pj) − L(j,p1)].

The first bracket is labeled data effect, the second policy effect. The
chosen path assigns interactions to the policy term. These are descriptive
contrasts. The first term also includes changes in key context if queries
depend on token labels. Changed group semantics can cause large support
loss. A positive change indicates greater distortion. The UI reports signed
percentage-point differences. Loss uses every row at each wave, independently
of fixed-cohort risk. The analysis does not optimize across releases.

## Limits and custody

At most 100,000 rows across tables per dataset per Phase 4, 200,000 modeled
unit-wave observations and 128 MiB of cumulative decoded Arrow table buffers
for sources and releases. Python objects and temporary transformations require
additional memory. PyArrow may allocate before a size check. No OS resource
sandbox. Studio generates 20–5,000 rows per wave and an equal number of orders.
Its independent report checker bounds per-query fraction components to 120
decimal digits. Use native replay for larger exact fractions.

Keep manifests, reports, source keys and files private. The report omits raw
identifiers, token strings, labels, paths and source queries. It retains dates,
counts, rates, query weights and digests, including per-wave fingerprints
of canonical verified release reports. These enable comparison and may be
sensitive. Report integrity is checked against trusted inputs by replay.
No external signature, proof of freshness, differential privacy guarantee,
real-world attack success estimate or automatic authorization is provided.
