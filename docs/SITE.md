# Site and discovery

The intended host is https://cohortfold.korayoner.dev/ and the planned source location is https://github.com/onerkoray/CohortFold. Their presence in this candidate does not claim that either is live.

| Path | Role | Search setting |
|---|---|---|
| / | Synthetic cohort and release comparison | Self-canonical, included |
| /guide.html | Interactive walkthrough and integrity steps | Self-canonical, included |
| /trust.html | Privacy, limitations and verification | Self-canonical, included |
| /studio.html | Browser workspace | Noindex and omitted from the sitemap |
| /og.png | Shared 1200 × 630 social card | Local image |

Each content page contains a separate title and description, Open Graph and Twitter fields, and structured data for the page, application and source. The application entry uses the RC version. No price, reviews, user count, artifact DOI or author research profiles are asserted. Search engines decide whether to index a URL or show a rich result.

The Vercel header file and static host rules are alternatives. The content security policy in the HTML limits connections. Server policy adds a frame restriction. Do not replace Studio's hashed script and style rules with the policy of the overview. Studio executes WASM and uses a local blob worker. Do not inject analytics, remote fonts, preview toolbars or automatic script rewriting.

The package is prepared for a future public host. For private review, use local files or an authenticated isolated environment. Search directives are not access control. A theme preference is stored only after an explicit selection. Links to other sites require navigation and may expose ordinary request metadata. No user inputs belong in links or query strings.
