# <img src="brand/logo.svg" width="36" alt=""> CohortFold

**Review what linked data releases reveal.** Explore a fixed cohort in your browser, compare disclosure risk with query accuracy and inspect the evidence behind a transformation.

[Open Studio](https://cohortfold.korayoner.dev/studio.html) · [Walkthrough](https://cohortfold.korayoner.dev/guide.html) · [Trust model](https://cohortfold.korayoner.dev/trust.html) · [Release notes](CHANGELOG.md)

> **1.0.0-rc.1** · Evaluation with synthetic data only. Unsigned. Independent security assessment and production acceptance are pending. The links above target the planned hosted edition. The checkout runs offline.

![In a synthetic cohort of 108, combining four releases places 49 members in groups under five. The fourth release alone places six in such groups.](brand/history.svg)

## A small group can appear across releases

Suppose four extracts describe the same 108 people. A person can belong to a large group in every extract and still have very few peers with the same **sequence** of observed values. In this example 41 people fall below five only after linkage. Two more already belonged to a small group in an earlier extract and six do in the last one. The combined count is 49. These are counts under a specified grouping rule. They do not measure confirmed identification.

## Try it offline

1. Extract the source archive. Open `web/index.html` in a current desktop Chromium browser. The smaller web archive starts at `index.html`.
2. Choose **Release 2** and compare 14 combined with four in that release alone. Switch to **Release 4** to see the example above.
3. Open **Studio → Validate & compile**. Check the planner gate, then select **Contract & DAG** to inspect customer and order keys.
4. In **Pareto Lab**, compare a masking rule with an age bucket. Use **Release history** to explore the retail cohort. Reset to the synthetic demo when finished.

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

CohortFold is the distribution name. ZeroLeak remains in the internal module names, CLI, test fixtures and versioned formats. Historical reports describe the component versions that produced them. This edition includes no manuscript, research replication package or claim of independent validation. The site kit, artwork, third-party components and fonts retain their [separate terms](web/KIT-SCOPE.txt).
