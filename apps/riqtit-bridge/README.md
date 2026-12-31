# Riqtit Bridge

A chat Apps-Engine app that bridges the **Riqtit** chat platform to the
**Riqtit Savings Engine** (the FastAPI + PostgreSQL FinTech microservice in
`services/riqtit-savings/`). It implements the chat-side surface of the
[Integration Contract](../../services/riqtit-savings/docs/INTEGRATION_CONTRACT.md)
(§4 machine auth, §4.2 receipt cards, §7 profile gate, §10 bridge app surface).

## What the app does

- **Settings** (Administration → Apps → Riqtit Bridge):
  - `webhook_secret` (**Webhook Secret**, required) — the shared HMAC-SHA256
    secret; must equal the `bridge_webhook_secret` setting in the savings
    service's Admin Control Plane (contract §4).
  - `service_url` (**Savings Service URL**, required) — base URL of the
    FastAPI service, e.g. `http://localhost:8000`.
  - `app_base_url` (**Savings Web App Base URL**, optional) — public URL of
    the savings web UI; used for links and the admin sidebar entry, falling
    back to the service URL when empty.
- **Slash command `/riqtit`** (with static previews):
  - `/riqtit` or `/riqtit status` — signed `GET /bridge/status`; when the
    profile is incomplete it opens the **Complete Your Riqtit Profile** modal
    (§7 fields), otherwise it delivers a personal status card (groups with
    state and next payout — slot S pays in cycle S per §8 — and goals with
    progress) via direct message.
  - `/riqtit create` — group-creation modal → signed `POST /bridge/create-group`;
    on success posts a receipt-style confirmation in the same room
    (state DRAFT, your slot, security deposit).
  - `/riqtit pay` — payment modal → signed `POST /bridge/pay-init`; the
    `authorization_url` is delivered to the user as a personal link/button.
  - `/riqtit admin` — restricted to users holding the `admin` role (the
    sender is re-read via `read.getUserReader().getById(...)` and `.roles`
    inspected); replies with the Control Plane link.
- **External component** `riqtit-admin` ("Riqtit Admin", contextual bar)
  pointing at `{app_base_url}/admin` (fallback `{service_url}/admin`).
- **App API** `receipts` — one `POST` endpoint (public visibility, unsecured;
  every request is HMAC-verified in the handler) receiving receipt cards from
  the savings service (contract §4.2) and posting them as uneditable
  system messages with the alias **Riqtit Savings**: payload title, the
  `fields` as a two-column style key/value list, a footer
  "Immutable system receipt — generated automatically", and — for
  `GROUP_ACTIVATED` — the `rule_hash` in monospace with the caption
  "Cryptographic rule proof (SHA-256) — rules are locked".

## HMAC machine auth (contract §4)

Every bridge → service call is signed with
`x-riqtit-signature: hex(hmac-sha256(secret, timestamp + "." + raw_body))`,
`x-riqtit-timestamp` (unix seconds, ±300 s tolerated) and — for acting-user
context — `x-riqtit-user-id`. The receipts endpoint verifies inbound requests
with the same scheme. The node built-in `crypto` module is used; it is
whitelisted by the Apps-Engine sandbox
(`packages/apps/src/server/compiler/modules/index.ts` and
`packages/apps/node-runtime/src/lib/require.ts`), so no pure-TypeScript HMAC
fallback is needed.

## Building

The app compiles against `@riqtit/apps-engine` from the repository workspace.
The workspace package ships **no build output** (`definition/` / `esm/` are
gitignored and unbuilt, and its `exports` point at those missing files), and
building it in place would write outside this directory — so the definition
layer is compiled **into this app's `vendor/` directory** from the exact
workspace sources, replicating the package's own build layout. The
`node_modules/@riqtit/*` symlinks point at those vendored builds, which makes
both `tsc` type-checking and the plain-node smoke load work.

```bash
cd apps/riqtit-bridge

# 0. one-time: vendored type/JS builds of the workspace packages
#    (node_modules/@riqtit/apps-engine -> ../../vendor/apps-engine,
#     node_modules/@riqtit/ui-kit     -> ../../vendor/ui-kit)
mkdir -p node_modules/@riqtit
ln -sfn ../../vendor/apps-engine node_modules/@riqtit/apps-engine   # after step 1
ln -sfn ../../vendor/ui-kit node_modules/@riqtit/ui-kit             # after step 1
../../node_modules/.bin/tsc -p tsconfig.vendor.ui-kit.json   # @riqtit/ui-kit declarations
../../node_modules/.bin/tsc -p tsconfig.vendor.json          # apps-engine definition/ (js + d.ts)

# 1. build the app -> dist/
../../node_modules/.bin/tsc -p tsconfig.json                 # zero errors, CommonJS output

# 2. smoke load (no chat server needed)
node -e "require('./dist/index.js'); console.log('loaded')"
```

At runtime inside the chat server the app keeps its
`@riqtit/apps-engine/...` imports — the sandbox provides that package
externally (`packages/apps/node-runtime/src/lib/require.ts` whitelists it) —
so the vendored build is a local compile/test aid only and is **not** part of
the shipped app package.

## Packaging and installing

Zip exactly these entries (the package parser expects `app.json` at the zip
root and `classFile: dist/index.js`):

```bash
cd apps/riqtit-bridge
zip -r ../riqtit-bridge.zip app.json icon.png dist
```

Upload the zip in Administration → Apps → Install app, then configure the two
required settings. The app registers its slash command, API and external
component during initialization.

## Receipts endpoint mount path

The Apps-Engine public API URL is `/api/apps/public/{appId}/{path}` where
`{appId}` is the app's **installed id** (the router is keyed by
`app.getID()`), so this app's receipts endpoint is:

```
POST {CHAT_INTERNAL_URL}/api/apps/public/870575fb-6e8a-4639-9bcc-b136792da234/receipts
```

The savings service's receipt poster
(`services/riqtit-savings/app/receipt_poster.py`) currently builds
`/api/apps/public/riqtit-bridge/receipts` (the nameSlug). The contract
(§4.2) defers to the Apps-Engine mount ("actual mount path per Apps-Engine
`IApi`"), and the package parser replaces any non-UUID app id with a random
UUID on install — so the stable UUID above is the correct, reproducible
target: point the service's receipt URL at it (or have the service read the
app id from configuration).

## Notes and deviations (definition over convenience)

- **tsconfig**: `moduleResolution: node16` (with `module: node16`) instead of
  the classic `node` — TypeScript 7 removed `node10` resolution outright
  (`error TS5108`). Output is still CommonJS.
- **Raw body for HMAC**: `IApiRequest` exposes only the *parsed* body (the
  host runs `bodyParser.json()` before the handler), so the receipts handler
  re-serializes the content canonically — plain `JSON.stringify` plus a
  Python `ensure_ascii`-compatible variant — and accepts a signature over
  any of the candidates (`src/lib/canonicalJson.ts`). Verified byte-exact
  against the service's signing code.
- **Two-column receipt fields**: this fork's `ISectionBlock` has no `fields`
  property, so the key/value list is rendered as context-block rows
  (label column + value column).
- **External component**: the definition's `IExternalComponent` has no
  role/permission restriction, so the "Riqtit Admin" entry cannot be limited
  to admins here; non-admins who open it hit the service's own admin gate
  (session cookie + admin role). The URL is captured at initialization —
  after changing the base URL settings, disable and re-enable the app (or
  restart the server) so the component picks up the new URL (the app logs a
  reminder via `onSettingUpdated`).
- **Personal cards**: status cards and payment links are delivered as direct
  messages (created on demand via the room creator) so savings data never
  lands in a shared channel; modal-open failures fall back to ephemeral
  notifications.

## Files

```
app.json                  app manifest (IAppInfo): id, name, nameSlug, version,
                          requiredApiVersion ^1.69.0, author, classFile dist/index.js,
                          iconFile icon.png, implements [IUIKitInteractionHandler]
icon.png                  32x32 #400D9D app icon
package.json              build manifest (excluded from yarn workspaces)
tsconfig.json             app build (strict, ES2020, node16)
tsconfig.vendor.json      vendored apps-engine definition build
tsconfig.vendor.ui-kit.json  vendored @riqtit/ui-kit declaration build
vendor/                   generated vendored builds (not shipped)
src/index.ts              RiqtitBridgeApp: settings, slash command, API,
                          external component, UIKit view submit/close handlers
src/lib/config.ts         setting ids, aliases, callback ids
src/lib/branding.ts       icon data URI (for IExternalComponent.icon)
src/lib/signing.ts        HMAC-SHA256 sign/verify (contract §4)
src/lib/canonicalJson.ts  raw-body reconstruction candidates
src/lib/service.ts        settings reader + signedFetch + response helpers
src/lib/blocks.ts         block-kit literal builders (stable ids, no BlockBuilder)
src/lib/format.ts         pesewas/percentage formatting
src/lib/messaging.ts      app-sender message cards + personal (DM) delivery
src/lib/statusCard.ts     personal status card
src/modals/common.ts      view state/metadata plumbing + input parsing
src/modals/profileModal.ts      "Complete Your Riqtit Profile" modal (§7)
src/modals/createGroupModal.ts  group creation modal
src/modals/payModal.ts           payment modal
src/modals/handlers.ts    modal submit handlers (validate → service → reply)
src/commands/RiqtitCommand.ts    the /riqtit slash command
src/api/ReceiptsApi.ts    receipts endpoint (HMAC-verified system cards)
```
