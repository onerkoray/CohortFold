# <img src="brand/logo.svg" width="36" alt=""> CohortFold

**Review privacy risk across repeated data releases.** Trace masking rules across related tables, measure how linking releases shrinks groups and compare the effects on query accuracy.

[**Open Studio**](https://cohortfold.korayoner.dev/studio.html) · [Interactive example](https://cohortfold.korayoner.dev/) · [Guide](https://cohortfold.korayoner.dev/guide.html) · [Trust model](https://cohortfold.korayoner.dev/trust.html) · [Build checks](https://github.com/onerkoray/CohortFold/actions/workflows/candidate.yml)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/studio-dark.png">
  <img src="docs/images/studio-light.png" width="100%" alt="CohortFold Studio overview with a four-release chart, seven field policies and the draft planner status. The linked count is 49 and the latest release alone gives 6.">
</picture>

*By [Koray Öner](https://korayoner.dev/) · [Open-source portfolio](https://oss.korayoner.dev/)*

> [!IMPORTANT]
> **Use synthetic data only.** The 1.0.0-rc.1 release candidate is unsigned. Independent security review and production acceptance are pending. The screenshots show the current Studio on `main`. The [RC1 downloads](https://github.com/onerkoray/CohortFold/releases/tag/v1.0.0-rc.1) contain the earlier interface.

## What changes when you link four releases?

In the synthetic example, **6 people** belong to small groups in the fourth release. Link all four releases and the count rises to **49**. The comparison follows the same 108 people throughout, even as others enter or leave the dataset.

A small group has fewer than five members. For one release, members must share an age band. For linked releases, they must share the entire sequence of age bands so far.

| Members in small groups | R1 | R2 | R3 | R4 |
| --- | ---: | ---: | ---: | ---: |
| This release alone | 0 | 4 | 2 | 6 |
| All releases through this point | 0 | 14 | 29 | 49 |
| Only after linking | 0 | 10 | 23 | 41 |

**41 people crossed the threshold only after linking.** Of the other eight, six were in a small group at R4 and two only in earlier releases. Small groups warrant review. They do not establish that anyone was identified.

[Reproduce the result in Release history](https://cohortfold.korayoner.dev/studio.html#history). Keep the defaults, choose **Small groups**, then switch between **R2** and **R4**. The [calculation check](scripts/check-history.mjs) compares Studio and the homepage across five thresholds.

<details>
<summary>See the risk and utility trends for the same four releases</summary>

![Release trends with the fixed cohort's single-release and linked match risk, alongside workload loss for each full release.](docs/images/release-history.png)

**Risk & loss** uses the fixed cohort for match risk and the entire population of each release for workload loss. With no common members, linked counts are undefined. [Read the assumptions](engine/docs/HISTORY-V1.md).

</details>

## Inspect a policy in Studio

Studio runs the Rust planner as WebAssembly in a Web Worker. The bundled examples work offline in desktop Chromium without an account or an API key. Switch sections with **Jump to**, **Ctrl+K** or **⌘K** on macOS.

| [Contract & DAG](https://cohortfold.korayoner.dev/studio.html#graph) | [Pareto Lab](https://cohortfold.korayoner.dev/studio.html#pareto) |
| --- | --- |
| ![Orders reference customers through the customer ID foreign key.](docs/images/contract-graph.png) | ![Two of six candidate age-band widths lie on the Pareto frontier. The 15-year option is selected.](docs/images/pareto-lab.png) |
| Follow a key across tables before changing its masking rule. | Compare feasible options by match risk and weighted query loss. |

### Trace a shared key

In **Overview → Field policies**, select **Pseudonymize**, then open `orders.customer_id`. Enable **Highlight connected tables** to see its link to `customers.customer_id`. Both fields use the same pseudonym namespace so the join can survive masking. Choose **Compile plan** to validate the draft without executing a release.

### Compare two age-band policies

[Pareto Lab](https://cohortfold.korayoner.dev/studio.html#pareto) uses a separate synthetic retail scenario with 140 customers and seed 101. Select the 15-year point and choose **Set A**. Select the 30-year point, choose **Set B**, then **Compare**.

| Metric | A · 15 years | B · 30 years |
| --- | ---: | ---: |
| Minimum group size | 24 | 24 |
| Mean match risk | 3.57% | 2.14% |
| Maximum match risk | 4.17% | 4.17% |
| Weighted utility loss | 33.59% | 38.02% |

Wider bands lower mean match risk in this example, while the maximum stays the same and query accuracy falls. The plot shows two dimensions. Studio evaluates every objective when it computes the frontier.

<details>
<summary>See the A/B comparison and individual query losses</summary>

![Studio compares the two policies side by side. With 30-year bands, customer count and order total are preserved, while age-based queries lose accuracy.](docs/images/comparison.png)

Selecting points only changes the comparison. Applying an eligible policy updates the draft and invalidates the previous plan.

</details>

## Run locally

For the **current interface**, open `web/studio.html` from a trusted checkout of `main` in desktop Chromium. The file includes its worker, fonts and WebAssembly module. See the [Studio guide](engine/studio/README-STUDIO.md) for controls and shortcuts.

For the **original RC1 build**, check the ZIP against the [published SHA-256 digests](https://github.com/onerkoray/CohortFold/releases/download/v1.0.0-rc.1/SHA256SUMS) before extraction. GitHub’s automatic source snapshots have different bytes.

- [Web ZIP](https://github.com/onerkoray/CohortFold/releases/download/v1.0.0-rc.1/CohortFold-Web-1.0.0-rc.1.zip) — Open `CohortFold-Web/index.html` for the offline demo.
- [Source ZIP](https://github.com/onerkoray/CohortFold/releases/download/v1.0.0-rc.1/CohortFold-Source-1.0.0-rc.1.zip) — Includes the Rust crates, Python adapters and verification tools. Start at `CohortFold/web/index.html`.

<details>
<summary>Verify a source archive or check a Git checkout</summary>

Check the archive digest against an independently trusted record before running any code. Matching checksums alone cannot authenticate the publisher.

From a freshly extracted source ZIP, run these commands with CPython 3.12 before creating any additional files.

```sh
python -IB verify.py --strict
python -IB engine/scripts/verify_package.py --strict
```

For a Git checkout, use CPython 3.12 and Node.js 22 or later.

```sh
python -IB scripts/check.py
```

See the [build guide](docs/BUILD.md) for offline checks, inventory rules and packaging.

</details>

## Data handling and scope

Studio keeps workspace data in memory and saves only an explicit theme preference when browser storage is available. Treat exported files as private. Closing a session does not guarantee secure erasure.

| Workflow | Scope |
| --- | --- |
| [Planning and scanning](engine/docs/STUDIO-V1.md) | Inspect contract metadata and scan bounded inputs locally. A successful plan or scan does not authorize publication. |
| [Arrow and Parquet](engine/docs/RELEASE-V1.md) | Run data transformations and full replay with the native tools. The [Rust risk adapter](native/README.md) scores an existing two-column projection. |
| [Evidence](engine/docs/EVIDENCE-V1.md) | Verify Ed25519 signatures and Merkle proofs against an independently trusted key. Verification cannot establish that a dataset is safe to publish. |
| [Local vault](engine/docs/VAULT-V1.md) | Manage encrypted snapshots and reversible pseudonyms with separate key custody. |

CohortFold is the distribution name. Internal modules, CLI commands and versioned formats retain the ZeroLeak name for compatibility.

[Contributing](CONTRIBUTING.md) · [Security policy](SECURITY.md) · [Apache-2.0](LICENSE) · [Component notices](NOTICE) · [Site kit, fonts and artwork](web/KIT-SCOPE.txt)
