# CohortFold 1.0.0-rc.2

This unsigned candidate is for synthetic evaluation. Its baseline is the public
Studio revision in commit `5ab13826531be3f5ec6ea6a5653b1d77e17fdb88`.
RC2 keeps the same worker and calculations. It also brings each keyboard-focused
section fully into view on narrow screens and keeps its focus outline inside the tab.
The displayed version and HTML revision comment identify RC2. RC1 remains a
separate historical distribution. The engine version stays at 0.11.0-rc.1.

## Choose a package

| File | Purpose |
| --- | --- |
| CohortFold-Web-1.0.0-rc.2.zip | Static web root and offline demo |
| CohortFold-Source-1.0.0-rc.2.zip | Source, tests, native tools and identical web payload |
| SHA256SUMS | SHA-256 digests of the two curated archives |

Open the extracted web package at `CohortFold-Web/index.html`. The corresponding
source entry is `CohortFold/web/index.html`. In either tree, the adjacent
`studio.html` opens directly. The engine-only launcher under
`engine/dist/studio/` retains its own start page. All three copies of Studio
must be byte-identical. The site links to the release catalogue so that an
unpublished version never points to a nonexistent download.

## Verify before use

Obtain checksums and tools through independently trusted channels. A person
who can replace both archives and their checksum file can make them agree.
The following checks detect inconsistency. They do not authenticate a publisher.

1. In a clean directory with just the two ZIPs and matching checksum file, run
   `sha256sum -c SHA256SUMS` on Linux. Both must pass.
2. From an independently trusted copy of this revision, run the following
   command with CPython 3.12. Supply the directory containing the three files.

   ```sh
   python -IB scripts/check_archives.py ../out-rc2 1.0.0-rc.2
   ```

   The verifier reads the curated ZIP profile without extracting or executing
   their contents. It checks paths, modes, sizes, file inventories, version
   labels, engine metadata and byte equality across distributions. The source
   web directory also includes the build inputs `kit.json` and `.kit-icons`.
   The web ZIP excludes both. GitHub-generated snapshots use another profile.
3. After extraction, in a fresh trusted source root, run the checks below
   before installing dependencies or compiling code.

   ```sh
   python -IB verify.py --strict
   python -IB engine/scripts/verify_package.py --strict
   python -IB scripts/check.py
   ```

   The third command also needs Node.js 22 or later. It rebuilds Studio from
   local inputs and checks embedded WASM against the standalone module.

## Repeat the review

Use [build instructions](BUILD.md) and the [engine review procedure](../engine/docs/HARDENING.md)
in a separate disposable copy. Rebuild with locked dependencies, compare two
fresh trees, then run these commands from the engine directory. For browser
checks use a trusted local Chromium executable with the locked Playwright
environment. Only synthetic fixtures belong in these tests.

```sh
cargo fmt --all --check
cargo clippy --workspace --all-targets --frozen -- -D warnings
cargo test --workspace --frozen
cargo build --frozen -p zeroleak-cli
python scripts/verify_golden.py
python scripts/verify_scan.py
python -m unittest discover -s tests -v
node tests/portable/parity.mjs
node tests/studio/unit.mjs
export PYTHONPATH=.
python tests/studio/parity.py
python tests/history/evaluation.py
python tests/vault/native.py
python tests/vault/independent.py
python tests/hardening/packages.py
for suite in portable studio history vault
do
  python "tests/$suite/browser.py"
done
```

Check the [native adapter](../native/README.md) separately. For the default
history panel, R4 shows 6 people below five in the current release, 49 in
the linked history and 41 only after linking. In Pareto Lab, compare 15 and
30 years at seed 101. Mean risk falls from 3.57% to 2.14% and workload loss
rises from 33.59% to 38.02%. These synthetic values are regression controls.

## Release boundary

Keep real records, unpublished writing, credentials, decrypted exports and
test workspaces out of both packages. Host only the extracted web root.
Preparing a candidate grants no deployment, publication or signing authority.
Independent security review, academic review, rights clearance, production
key custody and recovery, and operational acceptance remain separate from
internal testing. Automated Chromium checks do not establish physical Safari
support, assistive technology acceptance or WCAG conformance.
