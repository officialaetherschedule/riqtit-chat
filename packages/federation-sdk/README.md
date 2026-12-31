# @riqtit/federation-sdk

Matrix Federation SDK used by Riqtit for server-to-server federation
(SpecV2 transactions, key management, event graphs, application services).

This package is vendored into the Riqtit workspace so the whole application
builds from a single dependency tree. It is consumed through the workspace
protocol (`"@riqtit/federation-sdk": "workspace:~"`) and is not published.

- Runtime entry: `dist/index.js`
- Type declarations: `dist/index.d.ts`
- License: AGPL-3.0 — see [LICENSE](LICENSE). Upstream attribution for the
  original SDK is recorded in the repository's [CREDITS.md](../../CREDITS.md).

The MongoDB collections managed by this SDK use the `riqtit_federation_*`
and shared `riqtit_*` names, matching the rest of the application.
