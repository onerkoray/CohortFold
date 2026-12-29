# Software review controls

The historical Stage 20 assurance record is held separately. The earlier candidate checker binds a different UI and a study package and is excluded. Do not reuse it to authorize this build. Check both inventories, the offline distribution and current source before any transfer. Read SECURITY.md. Nothing in this distribution establishes a production audit, a publisher signature or an accessibility claim.

From a fresh engine directory run python scripts/verify_package.py --strict before generating any files. The independent build script scripts/reproduce.py requires a prepared offline toolchain. Keep fresh build results separate from historical measurements. Preserve private paths, credentials and reports outside the source tree.

## Native and browser builds

Use the pinned Rust toolchain including the WASM target and a Linux
x86_64 host with CPython 3.12. Install project requirements in a dedicated
environment. Network access is required to populate fresh dependency caches.
The wheel lock selects the tested glibc x86_64 platform with compatible
manylinux tags including 2.34. Other platforms need a separately reviewed lock.

```sh
rustup show
cargo fetch --locked
python -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: --require-hashes -r requirements-linux-py312.lock
python -m pip check
export PYTHONPATH=.
export CARGO_NET_OFFLINE=true
cargo fmt --all --check
cargo clippy --workspace --all-targets --frozen -- -D warnings
cargo test --workspace --frozen
cargo build --workspace --frozen
sh scripts/build_native.sh
sh scripts/build_portable.sh
python scripts/build_studio.py
python scripts/reproduce.py --compare-installed --out ../local-builds.json
python -m unittest discover -s tests -v
python tests/hardening/packages.py
python tests/hardening/stress.py
```

For offline Python installation prepare the wheelhouse with pip download
using the same lock, then install with --no-index --find-links pointing
to that directory. Browser tests separately require Node and Chromium.
See the CI workflow for commands. The full stress run uses --full and
--out with an unused filename. The repeat harness compares three fresh
processes against the archived Arrow bytes and requires the same encoder.
Run `PYTHONPATH=. python tests/hardening/repeat.py --out ../repeat.json`.

The reproducibility harness copies only source inputs into separate fresh
trees, one with spaces in its path. It disables Cargo network access and
incremental compilation, remaps compilation paths and compares six outputs.
Compiler, linker, system libraries, CPU architecture and dependency cache
are shared. Different Linux distributions can change native bytes. A change in the underlying release engine or its observed runtime files
can invalidate exact replay of older private evidence. Preserve the original
trusted environment alongside historical evidence. Never bypass replay.
No vault wire format, key derivation parameters or planner schema changed.

## Security changes and residual exposure

- Release metadata is size checked before hashing. JSON reads have a byte
  ceiling, reject duplicate keys and non-finite values and require UTF-8.
  Manifest comparisons distinguish boolean, integer and floating-point types.
- Secret reads validate the open file descriptor and directory entry, byte
  count, timestamps and link count. POSIX additionally requires ownership
  and private permissions. Release operations check key continuity before
  committing output or returning verification. Evidence creation checks
  the signing key again. Top-level release directory links are refused.
- Use trusted, exclusively controlled parent directories, a trusted planner,
  private temporary storage and operating-system isolation. These checks
  cannot prevent all concurrent modifications. Windows ACL review remains
  separate. Links in ancestor directories and hostile native decoders remain
  outside the guarantee. Deleting temporary files does not guarantee erasure.
- The browser tests include actual offline operation, same-origin network
  sentinels, worker isolation, deadline cancellation and content security
  policy. A compromised host or browser can still observe the plaintext.
- The historical packaging program is omitted from this staged source. The current inventory lists the retained engine files.

## Dependency and notice audit

The JSON evidence records package URLs, versions, licenses, checksums and
reviewed advisory intervals. Cargo archive hashes were checked against the
lock. Notice files were recollected from the pinned toolchain and exact
crate sources and compared bytewise. The two font binaries and OFL notices
are hashed. 
Original code remains Apache-2.0. Keep the upstream notices with the product.

The 2026-12-29 OSV snapshot contained 3,376 crates.io records. Ten distinct advisory
IDs concerned names in the dependency closure. Some IDs describe the same
issue. None matched a pinned version in this snapshot. For example the two
reviewed serde_json ranges ending at 1.0.157 exclude that fixed version.
The release-specific PyPI responses listed no active advisory for the nine
locked wheels. These are point-in-time metadata checks. See
[OSV data](https://google.github.io/osv.dev/data/) and
[PyPI release JSON](https://docs.pypi.org/api/json/).

To refresh, place the official crates.io all.zip at INPUT/crates.zip,
each version-specific PyPI response at INPUT/pypi/NAME.json, and wheel
files verified by pip download at INPUT/wheels/. Use the lowercase package
names from the lock. Run after cargo fetch in a trusted workspace.

```sh
python scripts/supply_chain.py --inputs INPUT --as-of YYYY-MM-DD --out ../review.json
python scripts/collect_portable_licenses.py --output ../current-notices
diff -qr dist/third-party-notices ../current-notices
```

Inspect the new report before adopting it. The range reader intentionally
supports the numeric stable ranges seen in this snapshot. Unsupported
comparators require review. The offline command checks stored evidence,
without fetching updated advisories. ReportLab 4.4.10 is an optional
authoring tool for the excluded historical paper. It is outside the runtime
lock. This assessment excludes the OS, compiler, browser, Node, native
libraries embedded inside wheels and the paper toolchain. It provides no
legal clearance, independent cryptographic review or security certification.

