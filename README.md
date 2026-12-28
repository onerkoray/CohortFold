# <img src="brand/logo.svg" width="36" alt=""> CohortFold

By [Koray Öner](https://korayoner.dev/) · [Open-source portfolio](https://oss.korayoner.dev/)

**How much more can someone learn by linking successive data releases?** CohortFold shows how groups shrink across releases, how masking affects analytical queries and what a signed result can establish. The interactive workspace runs locally in your browser using Rust and WebAssembly.

[Open Studio](https://cohortfold.korayoner.dev/studio.html) · [Explore the example](https://cohortfold.korayoner.dev/) · [Download RC1](https://github.com/onerkoray/CohortFold/releases/tag/v1.0.0-rc.1) · [Trust model](https://cohortfold.korayoner.dev/trust.html) · [Build checks](https://github.com/onerkoray/CohortFold/actions/workflows/candidate.yml)

> **1.0.0-rc.1** is an unsigned release candidate for synthetic data. Independent security review and production acceptance are pending. Keep confidential records out of the demo.

## Four releases, one cohort

![In a synthetic cohort of 108, combining four releases places 49 members in groups under five. The fourth release alone places six in such groups.](brand/history.svg)

Each of the four releases contains a slightly different population. We follow the **108 people present in all four**. A small group contains fewer than five people with the same observed values.

| Observation | Members in small groups |
| --- | ---: |
| Fourth release viewed alone | 6 |
| Complete history across all four releases | 49 |
| Of those 49, people who never fell below five in any single release | 41 |

The other eight appeared in a small group at least once. Six did so in the final release and two only in earlier releases. Small groups warrant review. They do not establish that a person was identified.

[Reproduce this comparison in Studio](https://cohortfold.korayoner.dev/studio.html#history) with the default settings. Select **R4** and compare **Linked below k = 5** with **Below k only after composition**.

## Try it offline

| Download | Use it for | Start here after extraction |
| --- | --- | --- |
| [Web ZIP](https://github.com/onerkoray/CohortFold/releases/download/v1.0.0-rc.1/CohortFold-Web-1.0.0-rc.1.zip) | Standalone browser demo | `CohortFold-Web/index.html` |
| [Source ZIP](https://github.com/onerkoray/CohortFold/releases/download/v1.0.0-rc.1/CohortFold-Source-1.0.0-rc.1.zip) | Rust, WASM, Python adapters and verification tools | `CohortFold/web/index.html` |

1. Check the [published SHA-256 digests](https://github.com/onerkoray/CohortFold/releases/download/v1.0.0-rc.1/SHA256SUMS) against the named archives. GitHub’s automatically generated snapshots have different bytes.
2. Open the start page in a current desktop Chromium browser. Select **Release 2** to compare 14 members after linkage with four in that release alone.
3. Open **Studio → Validate & compile**. Inspect the customer and order keys under **Contract & DAG**.
4. In **Pareto Lab**, compare policies and inspect the queries that lose accuracy. The [walkthrough](https://cohortfold.korayoner.dev/guide.html) explains each step.

The browser needs no installation, server, API token or analytics service. It remembers an explicit theme preference when storage is available. Workspace records stay in memory unless you export them. Files you save may contain sensitive material.

## Choose a workflow

| Task | Where to start | Scope |
|---|---|---|
| Inspect a policy | [Studio](engine/docs/STUDIO-V1.md) | Offline graph editor, synthetic scenarios and bounded inputs |
| Compare releases | [History](engine/docs/HISTORY-V1.md) | Fixed-cohort linkage and changes in utility |
| Process columnar data | [Native pipeline](engine/docs/RELEASE-V1.md) | Rust planner with Python and Arrow, separate setup |
| Score an existing projection | [Risk adapter](native/README.md) | Optional two-column Rust calculation |
| Inspect a commitment | [Evidence](engine/docs/EVIDENCE-V1.md) | Ed25519 and Merkle verification under an independently trusted key |
| Review reversible mappings | [Vault](engine/docs/VAULT-V1.md) | Local encrypted snapshots with separate key custody |

## Check a copy

From the freshly extracted source ZIP, before creating any files, use CPython 3.12.

```sh
python -IB verify.py --strict
python -IB engine/scripts/verify_package.py --strict
```

For a Git checkout use `python -IB scripts/check.py` with Node.js 22 or later. Compare the outer digest against a separate trusted record before running any code. A matching inventory alone cannot establish who produced an archive.

[Repository guide](docs/BUILD.md) · [Contributing](CONTRIBUTING.md) · [Security policy](SECURITY.md) · [Apache-2.0](LICENSE) · [Component notices](NOTICE)

CohortFold is the distribution name. ZeroLeak remains in the internal module names, CLI, test fixtures and versioned formats. Historical reports describe the component versions that produced them. The site kit, artwork, third-party components and fonts retain their [separate terms](web/KIT-SCOPE.txt).
