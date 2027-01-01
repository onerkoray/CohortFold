# Build and review

Use a trusted clean extraction on Linux or Windows with CPython 3.12 and Node.js 22 or later. No package installation is needed to inspect this snapshot. Verify the distribution against an independent digest before executing bundled code.

## Curated packages

```sh
python -IB scripts/check.py
python -IB scripts/package.py ../out-rc2
python -IB scripts/check_archives.py ../out-rc2 1.0.0-rc.2
```

The packaging command creates unsigned source and web ZIPs in an empty directory. Only entries in the stored inventories are selected. New and ignored files cannot enter the packages by accident. The strict root verifier is for a pristine extraction, since a Git checkout includes additional files. For byte-for-byte ZIP comparisons use the same Python and zlib versions.

The check compares the regenerated Studio files byte for byte, including the UTF-8 metadata with LF line endings. It rebuilds the two offline Studio HTML files from local inputs and the **bundled** WebAssembly binary. It verifies inline CSP hashes, site generation, local links and discovery metadata. It checks the stored advisory evidence and runs offline regression controls. It does not compile Rust, refresh advisories or sign a release. The archive check can also run separately on a downloaded pair. See the [candidate review guide](RC2.md). See [engine instructions](../engine/README.md) and [native adapter](../native/README.md) for component-specific builds. Do not change the recorded protocol versions to match the distribution tag.

## Presentation edits

The source for the three product pages lives under scripts/pages. The kit supplies the project catalogue and shared shell. Its CSS is the portfolio copy. The local JS adaptation keeps the public byline, avoids a personal profile graph and supports a three-page sitemap, offline assets and an accessible brand name. Preserve these differences when syncing upstream.

```sh
python -IB engine/scripts/build_studio.py
node scripts/site.mjs
node scripts/kit/kit.mjs check web
```

Regenerate icons after a logo or tagline change. The optional kit icon tool uses an externally supplied @resvg/resvg-js module and local Inter and JetBrains Mono TTFs via KIT_RESVG and KIT_FONTS. Keep font licences and the [kit terms](../scripts/kit/LICENSE). The runtime uses the bundled WOFF2 assets.

Review changes before renewing inventories. From a trusted checkout with reviewed files staged, run `python -IB scripts/inventory.py` and inspect the manifest diff before committing. The command reads only Git-tracked paths. Never use it to silence an unexpected integrity failure.

## Distribution boundary

The web ZIP contains only static files, host rules, third-party notices and an inventory. Use the extracted web root for a host. The root of the source repository also contains development files. Do not serve that directory. No CI job deploys, pushes tags or uploads artifacts. A release manager must separately authorize any external publication.
