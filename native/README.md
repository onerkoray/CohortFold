# Native risk adapter · 1.0.0

This optional Rust component scores equality groups in an already released
two-column projection. It computes class counts, minimum k, row shares below
k and in singleton classes, mean and maximum conditional risk. It does not
read vaults, issue certificates, verify a release or compute attribute risk.
Keep the original engine for those operations. No changes to existing policies,
Rust WASM payloads, vault formats, signatures or command names are required.

## Linux quick start

From the source root use Rust 1.85.1 with Cargo, rustfmt and Clippy and
CPython 3.12 on x86-64 Linux. The native crate has zero external dependencies.
The columnar wrapper reuses the locked engine environment. Run the archive
inventory check before creating the environment. Use trusted input directories
and trusted executables. Example paths below are local to the review.

```sh
python verify.py --strict
python -m venv ../cf-env
. ../cf-env/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r engine/requirements-linux-py312.lock
sh native/build.sh
(cd native && cargo fmt --check && cargo clippy --frozen --all-targets -- -D warnings && cargo test --release --frozen)
PYTHONPATH=engine:. python -m native.test_profile
PYTHONPATH=engine:. python -m native.risk_adapter ../projection.parquet --fields age=integer region=text --k 5 --threads 1
```

Provide exactly the two named columns as non-nullable values in a local
Parquet or Arrow IPC file. Supported logical types are integer (int64),
text (UTF-8), boolean, date (date32) and decimal (decimal128). The six
large integration cases use integer and text. Other types inherit the
engine schema checks. No trimming, case folding, time-zone conversion,
normalization or null equality is assumed. Ratios are exact fraction strings.
An empty table, a mismatch or a limit violation is an error. No report should
be consumed after a nonzero exit. A larger k in this report is not a release
decision and need not protect against concentrated outcomes.

## Limits and algorithm

1. The Python adapter reads batches twice. The first scan assigns bounded,
   per-column dictionary codes and measures cardinality. The second streams
   codes to a child process via a local pipe. Dictionary order and a digest
   of the complete encoded row sequence are checked before accepting output.
   A digest detects changes to projected values. It cannot authenticate the
   file or prevent concurrent replacement. Use immutable snapshots.
2. The domain has at most 100,000 values per adapter column and a combined
   estimated 32 MiB dictionary payload budget, excluding Python object overhead.
   The underlying reader enforces row, schema, metadata and decoded batch
   limits. Such checks cannot bound every allocation made by native decoders.
   Use OS-level memory and time controls for untrusted inputs.
3. The Rust path accepts 1 through 10 million rows, two nonzero cardinalities
   each at most 10 million, and at most one million observed groups. For a
   Cartesian domain of at most 262,144 cells it uses a flat u32 array.
   Larger domains use a randomized standard-library hash table. Each path
   rejects out-of-range codes. Both convert counts into a sorted frequency
   histogram. Sparse memory grows with observed group count, up to the cap.
4. Updates process batches of at most 262,144 rows. With two to eight requested
   workers, batches of at least 65,536 rows use scoped workers and merge local
   counters. Smaller batches are serial. Avoid oversubscription. Measured
   parallel results did not justify changing the one-worker default.
5. CFR1 uses four magic bytes, followed by three little-endian u32 values
   for both cardinalities and row count. Exactly two little-endian u32 codes
   per row follow. Input must end immediately. The CLI emits JSON with
   rows, bins (alternating size and frequency) and ns (benchmark samples).
   Production input is streaming. The separate --bench mode accepts only
   one batch and uses repeated preloaded slices. Do not expose the CLI to
   untrusted clients or treat category codes as anonymous data.

The optional comparison replay stays in the private full source.
