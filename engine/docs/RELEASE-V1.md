# Release adapter v1

## Architecture and trust

Rust remains the authoritative contract/policy compiler. The native reference adapter uses CPython, official Apache Arrow Python bindings (PyArrow 25.0.1), and standard-library HMAC/SHA-256, SQLite and OS APIs. The Rust Arrow crates were not installed in the local environment. There is no Rust-native Arrow implementation in this milestone. No new networking service is required. The trusted planner executable, Python runtime, PyArrow binaries, OS, local input paths and policy remain part of the trusted computing base.

The pipeline:
1. Compile the exact contract and policy with the version-matched Rust CLI. Reject policy fingerprint drift.
2. Select precisely the contract's named tables, using explicit format/directory and a fixed extension. Do not infer filenames, inspect arbitrary datasets or recursively discover files.
3. Hash source files; open one table at a time as record batches. Reject schema drift and unsupported types. Emit a new staged table with policy actions; strip schema/field metadata and disable Parquet column statistics.
4. Reopen both input and staged output independently. Align record batches across different physical boundaries; compare exact values using a separately implemented oracle. Independently index source and output PK/FK tuples; require uniqueness, no prohibited nulls and no dangling references.
5. Require unchanged input digests; produce a private manifest of policy/contract binding, counts and source/output fingerprints. Rename the staged directory on the same filesystem after all checks. Failed operations yield generic codes, no success report, and clean the temporary directory during normal exception handling.
6. A separate verify command repeats row-level and relational checks and compares the manifest and both file hashes. Reject extra files in the output directory.

The source is not written. The destination must not already exist; use trusted paths/parent directories. No guarantee against concurrent adversarial filesystem changes, ABA replacement, malicious privileged users, power loss or forcibly terminated processes. No crash-durable fsync protocol, encryption at rest, OS quota, secure deletion or full transactional filesystem is claimed.

## Format and type contract

Single file per declared table: .parquet or .arrow (Arrow IPC **file**, not IPC stream, Feather aliases or a directory dataset). Read and write supported in all four directions. Physical types: UTF-8 string, signed int64, boolean, date32, decimal128; precision and scale preserved exactly. Source metadata and ordering are not propagated; canonical output column order is alphabetical. Exact field name set required, unique names; declared non-null constraints are checked on data. Output nullability and schema metadata must match. No implicit coercion, float, binary, map, struct, list, timezone, extension or dictionary data types. Empty source tables are supported; a table with every column dropped is rejected. A compatible Parquet physical representation may be decoded by Arrow into the required logical type. Parquet page checksums are checked when present; absence does not prove integrity or authenticity.

Bounds: 8 GiB per file, 10 million rows/table, 100,000 row groups or IPC batches, claimed Parquet row group byte size <=256 MiB, decoded batch <=128 MiB, UTF-8 cell <=1 MiB, target batch 8,192 rows. Thrift metadata string/container caps. Arrow decoding can allocate before these post-decoding checks; compressed malicious files or wide schemas can still exhaust memory. No adversarial decompression sandbox yet. SQLite digest index page cap about 4 GiB at default 4 KiB pages; cache target 8 MiB, not a total memory guarantee. Disk use scales with distinct key tuples and relations.

## Actions and token derivation

- keep: preserve exact logical values; drop: omit field; redact: non-null UTF-8 replaced by [REDACTED]; bucket: mathematical floor to width multiple, signed 64-bit overflow rejected; pseudonymize: non-null UTF-8 replaced by zl1_ plus full 64-character lowercase hex HMAC-SHA256.
- Nulls preserved, except dropped fields. No raw-value normalization, trimming or collation changes. Exact Unicode bytes for equality.
- Key: externally supplied 32 bytes of entropy; keygen uses OS CSPRNG, exclusive creation and mode 0600 on POSIX. Refuse group/other permission bits there. No key on command line, in the manifest or in the package. Windows ACL validation is not implemented.
- Token message: concatenate five frames, each unsigned 32-bit big-endian byte length then UTF-8 bytes: ZeroLeak/token/v1, dataset_id, release_id, namespace, value. HMAC-SHA256 with key. No truncation, reversible encryption or vault. Same dataset/release/namespace/value/key gives same token across declared PK/FK members. Different release, namespace or dataset separates domains; deliberately reused release ID and key remains linkable. Use a fresh release ID and protected high-entropy key per disclosure unless explicitly choosing linkage.
- PK tuple uniqueness and FK endpoints are checked for both input and output. Foreign keys use MATCH FULL: all-null tuples allowed if columns nullable; partially-null tuples rejected. Physical types of referenced columns must match, including decimal scale/precision. Composite ordering is preserved. Cycles and forward references handled by deferred query after all tables.
- The SQLite key index stores keyed HMAC digests of canonical ordered string tuples, not raw identifiers; domain-separated from token HMAC. Equality assumes negligible HMAC collisions, checked relationally by source and output uniqueness. This is not formal collision-freedom or universal non-key token collision detection. Index files are private and temporary, but crash residue and forensic recovery are possible.

## Independent verification

Verifier does not import the transformation module. It computes token frames and buckets differently, checks every retained cell and exact row order, then performs SQL set membership on keyed tuple indexes. This is implementation diversity, not external independent audit: both implementations share Python, PyArrow, trusted policy and format reader. The manifest is not signed; a trusted source, contract, policy and key are needed for independent replay. No privacy/compliance certificate or anonymity guarantee. Retained public fields and repeated releases may remain sensitive. No automatic classification changes.

## Reproduce

See README and tests/test_release.py. Never use a benchmark key in production. Do not distribute private manifest, input hashes, key, staging artifacts or actual source files.
