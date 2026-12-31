# Riqtit Savings Engine — Integration Contract (v1)

This document is the single source of truth shared by every component of the
Savings Engine. The FastAPI service (`services/riqtit-savings/`), the chat
bridge app (`apps/riqtit-bridge/`), the admin control plane UI and the docs
all implement exactly what is written here.

## 1. Conventions

- **Money**: `BIGINT` minor units — pesewas (`1 GHS = 100 pesewas`). JSON
  fields carrying money are named `*_pesewas` and are integers. Never floats.
- **Identity**: users are identified by `chat_user_id` (the chat server's user
  id string) plus an internal `user UUID`.
- **Timestamps**: ISO-8601 UTC strings in JSON.
- **Branding**: the chat platform is called **Riqtit** everywhere. The
  repository CI (`scripts/ci/brand-check.mjs`) fails on any occurrence of the
  upstream's old brand name — in any spelling — in any new file; never write
  it, not even in comments or examples.
  Env vars use the `CHAT_*` prefix (not the upstream brand prefix).

## 2. Environment (`.env` — infrastructure only)

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL 16+ connection string (e.g. `postgresql+psycopg2://riqtit_savings:...@localhost:5433/riqtit_savings`) |
| `REDIS_URL` | Redis URL for Celery (`redis://localhost:6379/0`) |
| `CHAT_INTERNAL_URL` | Base URL of the Riqtit chat server (OAuth2 server + REST API) |
| `CHAT_OAUTH_CLIENT_ID` / `CHAT_OAUTH_CLIENT_SECRET` | OAuth app credentials registered in the chat server (Administration → Third-party login) |
| `MASTER_ENCRYPTION_KEY` | 32-byte base64 key. AES-256-GCM encrypts secrets in `system_settings`; the JWT signing key is derived from it via HKDF |
| `APP_BASE_URL` | Public HTTPS URL of this service (used for OAuth redirect + Paystack callbacks) |

Everything else is configured in the **Admin Control Plane** and stored in
the `system_settings` table (see §6).

## 3. Chart of accounts (ledger)

Balances are always `SUM(credit) - SUM(debit)` over `ledger_entries`.

| Account code | Type | Meaning |
|---|---|---|
| `ESCROW` | asset | Funds currently held at Paystack (reconciles against Paystack balance) |
| `PLATFORM_REVENUE` | liability | Fees earned by the platform |
| `USER_DEPOSIT:<user_id>:<group_id>` | liability | A member's security-deposit balance in a group |
| `USER_SAVINGS:<user_id>` | liability | An individual's goal-savings balance |
| `GROUP_RESERVE:<group_id>` | liability | A group's 1% reserve buffer |
| `MERCHANT:<merchant_id>` | liability | Affiliate share owed to a partner merchant |

Canonical journal entries (each is one balanced `transaction_group_id`):

| Event | Entries |
|---|---|
| Deposit / contribution received (webhook `charge.success`) | D `ESCROW` X → C `USER_DEPOSIT:<u>:<g>` or `USER_SAVINGS:<u>` X |
| Group reserve buffer (1% of contribution) | D `USER_DEPOSIT:<u>:<g>` B → C `GROUP_RESERVE:<g>` B |
| Payout of amount A with platform fee F | D `USER_DEPOSIT:<u>:<g>` A+F → C `ESCROW` A, C `PLATFORM_REVENUE` F |
| Late admin fee L | D `USER_DEPOSIT:<u>:<g>` L → C `PLATFORM_REVENUE` L |
| Early-exit / default penalty P | D `USER_DEPOSIT:<u>:<g>` P → C `GROUP_RESERVE:<g>` P |
| Default sweep of remaining deposit R | D `USER_DEPOSIT:<u>:<g>` R → C `GROUP_RESERVE:<g>` R |
| Reserve refund at completion | D `GROUP_RESERVE:<g>` R → C `USER_DEPOSIT:<u>:<g>` r (per member) |
| Individual early withdrawal, amount A, penalty P | D `USER_SAVINGS:<u>` A+P → C `ESCROW` A, C `PLATFORM_REVENUE` P |
| Merchant split disbursement, user amount A, affiliate cut S | D `USER_DEPOSIT:<u>:<g>` A+S → C `ESCROW` A, C `MERCHANT:<m>` S |

## 4. Machine auth — Savings service ↔ Bridge app

All requests between the two services (either direction) are signed with
**HMAC-SHA256** using a shared secret configured on both sides
(`bridge_webhook_secret` in `system_settings`, and the bridge app setting
`Webhook Secret` in the chat admin UI — the same value).

Headers on every signed request:

```
x-riqtit-signature: <hex hmac-sha256(secret, timestamp + "." + raw_body)>
x-riqtit-timestamp: <unix seconds>; reject if |now - ts| > 300
```

Requests from the bridge to the service additionally carry
`x-riqtit-user-id: <chat_user_id>` (the acting chat user) — the service
resolves/marks that user; the bridge itself never sees tokens.

### 4.1 Bridge → service (bridge API, prefix `/bridge`, all HMAC-signed)

| Method & path | Body | Response |
|---|---|---|
| `POST /bridge/profile-status` | `{"chat_user_id": "…"}` | `200 {"user_exists": bool, "profile_completed": bool, "missing_fields": ["date_of_birth", …], "eligible": bool}` |
| `POST /bridge/complete-profile` | `{"chat_user_id","full_name","date_of_birth","gender","country_code","phone_e164","city_region?"}` | `200 {"ok": true}` / `403 {"error":"ERR_UNDERAGE_USER_FORBIDDEN"}` / `422` |
| `POST /bridge/create-group` | `{"chat_user_id","name","visibility","contribution_amount_pesewas","cadence_days","deposit_policy","target_members","room_id"}` | `201 {"group_id","state","slot_number","security_deposit_pesewas"}` |
| `POST /bridge/groups/<group_id>/join` | `{"chat_user_id","room_id?}` | `200 {"slot_number","security_deposit_pesewas"}` |
| `POST /bridge/pay-init` | `{"chat_user_id","purpose":"CONTRIBUTION"|"GOAL_DEPOSIT"|"SECURITY_DEPOSIT","group_id?","goal_id?","amount_pesewas"}` | `200 {"authorization_url","reference","access_code"}` |
| `GET  /bridge/status` | query `chat_user_id`, optional `group_id` | `200 {"profile":{…},"groups":[{…}],"goals":[{…}]}` |

Financial routes additionally enforce profile completion for the acting user
(`428 {"error":"ERR_PROFILE_INCOMPLETE","missing_fields":[…]}`).

### 4.2 Service → bridge (receipt cards, posted to the bridge's app API)

The bridge registers a chat App API endpoint — Apps-Engine mounts app APIs
under the app's installed id, so the service posts to
`POST {CHAT_INTERNAL_URL}/api/apps/public/{bridge_app_id}/receipts`
where `bridge_app_id` is the `bridge_app_id` system setting (seeded with the
bridge manifest's id; adjust it in the Control Plane if the app is installed
under a different id), HMAC-signed per §4, body:

```json
{
  "type": "GROUP_ACTIVATED | CONTRIBUTION_PAID | DEPOSIT_DEDUCTED | MEMBER_OPTED_OUT | PAYOUT_DISBURSED",
  "group_id": "uuid",
  "room_id": "chat room id to post into (from group creation)",
  "occurred_at": "ISO-8601",
  "actor_user_id": "chat_user_id or null",
  "title": "Riqtit Savings Receipt",
  "fields": [ {"label": "Amount", "value": "GHS 50.00"}, … ],
  "rule_hash": "sha256 hex (GROUP_ACTIVATED only)",
  "rules": { …canonical rules JSON (GROUP_ACTIVATED only)… }
}
```

The bridge renders this as a **system receipt card** (blockkit message sent by
the app; the app's messages are by design uneditable by users) in `room_id`.
For `GROUP_ACTIVATED` the card includes the `rule_hash` proof and full rules
table.

## 5. Human API (browser / app webview, prefix `/`, session = JWT cookie)

Errors are JSON `{"error": "<CODE>", "detail": …}` with codes:
`ERR_UNDERAGE_USER_FORBIDDEN` (403), `ERR_PROFILE_INCOMPLETE` (428),
`ERR_WALLET_FROZEN` (403), `ERR_NOT_FOUND` (404), `ERR_FORBIDDEN` (403),
`ERR_UNBALANCED_LEDGER_GROUP`, `ERR_LEDGER_IMMUTABLE`,
`ERR_ACTIVE_GROUP_RULES_LOCKED`, `ERR_ACTIVE_GROUP_DELETE_FORBIDDEN`.

| Method & path | Notes |
|---|---|
| `GET /auth/login` | Redirects to `{CHAT_INTERNAL_URL}/oauth/authorize?response_type=code&client_id=…&redirect_uri={APP_BASE_URL}/auth/callback&state=…` |
| `GET /auth/callback` | Exchanges code (`client_secret_post`), reads `/oauth/userinfo` + `/api/v1/me` (roles) via the user token, syncs admin role, sets session cookie, redirects to `/admin` (admins) or `/me` |
| `GET /auth/logout` | Clears cookie |
| `GET /me` · `GET/PUT /me/profile` | Profile read/update; PUT enforces the 18+ gate (403) and only permits the fields in §7 |
| `POST /savings/goals` · `GET /savings/goals` | `{"name","target_pesewas","target_date?"}` |
| `POST /savings/goals/<id>/deposit` | `{"amount_pesewas"}` → `{"authorization_url","reference"}` |
| `POST /savings/goals/<id>/withdraw` | early withdrawal w/ penalty (§3) |
| `POST /groups` · `GET /groups` · `GET /groups/<id>` | create/list/inspect |
| `POST /groups/<id>/join` | join + slot assignment + deposit invoice |
| `POST /groups/<id>/activate` | creator-only: FUNDING_LOCK→ACTIVE, computes `rule_hash`, posts GROUP_ACTIVATED receipt |
| `POST /groups/<id>/leave` | opt-out per state machine |
| `GET /legal/terms` · `GET /legal/privacy` | rendered legal documents |

## 6. Admin Control Plane (session cookie + admin role)

Pages (HTML): `/admin` (dashboard), `/admin/settings`, `/admin/payouts`,
`/admin/groups`, `/admin/groups/<id>`, `/admin/merchants`, `/admin/kyc`,
`/admin/audit`.

JSON endpoints used by the pages:

| Method & path | Notes |
|---|---|
| `GET /admin/api/telemetry` | `{"escrow_float_pesewas", "locked_deposits_pesewas", "available_deposits_pesewas", "platform_revenue_pesewas", "reserve_pesewas", "payouts_pending", "payouts_failed"}` |
| `GET /admin/api/settings` | all settings; secrets masked as `"__SET__"` |
| `PUT /admin/api/settings/<key>` | `{"value": …}`; writes audit; secrets stored encrypted |
| `POST /admin/api/settings/test-paystack` | calls Paystack balance with current keys → `{"ok", "mode", "message"}` |
| `GET /admin/api/payouts?status=` | queue rows |
| `POST /admin/api/payouts/<id>/retry` | idempotent retry |
| `POST /admin/api/payouts/<id>/approve` · `/hold` | high-value sign-off |
| `POST /admin/api/payouts/pause` · `/resume` | global auto-payout toggle (writes `auto_payout_enabled` setting + audit) |
| `GET /admin/api/groups` · `GET /admin/api/groups/<id>` | oversight incl. `rule_hash`, misses, waitlists |
| `POST /admin/api/users/<id>/freeze` · `/unfreeze` | wallet freeze |
| `GET /admin/api/merchants` · `POST /admin/api/merchants` · `PUT /admin/api/merchants/<id>` | subaccount code + split bps 300–700 |
| `GET /admin/api/kyc` · `POST /admin/api/kyc/<id>/approve` · `/reject` | KYC queue |
| `GET /admin/api/audit?action=&actor_id=&from=&to=&export=json|csv` | audit explorer + export |
| `POST /admin/api/reconciliation` | Paystack balance vs `ESCROW` ledger balance |

`system_settings` keys seeded by migrations (all live-editable):

`paystack_mode`(`TEST`|`LIVE`), `paystack_public_key`(secret),
`paystack_secret_key`(secret), `paystack_webhook_secret`(secret),
`bridge_webhook_secret`(secret), `auto_payout_enabled`(bool),
`payout_schedule_mode`(`INSTANT_ON_POT_FULL`|`SCHEDULED_TIME_GMT`|`MANUAL_ADMIN_APPROVAL_ABOVE_THRESHOLD`),
`manual_approval_threshold_pesewas`(int), `settlement_cutoff_utc`(string `HH:MM`),
`grace_period_hours`(int), `platform_payout_fee_bps`(int),
`group_reserve_buffer_bps`(int), `late_admin_fee_pesewas`(int),
`pre_payout_early_exit_penalty_bps`(int), `instant_payout_express_fee_pesewas`(int),
`slot_deposit_multipliers`(json `{"early":2.5,"middle":1.5,"late":1.0}`),
`public_groups_enabled`, `private_groups_enabled`, `individual_savings_enabled` (bools).

## 7. Profile & age gate

Mandatory fields before any financial endpoint (all signups, including Google
OAuth): `full_name`, `date_of_birth` (strict `age >= 18` at signup — API 403 +
DB `users_adult_only` CHECK), `gender` (`MALE`|`FEMALE`|`PREFER_NOT_TO_SAY`),
`country_code` (ISO 3166-1 alpha-2), `phone_e164` (verified mobile), optional
`city_region`. Financial endpoints return `428 ERR_PROFILE_INCOMPLETE` with
`missing_fields` until `profile_completed = TRUE`.

## 8. Group state machine (settlement worker)

States: `DRAFT → FUNDING_LOCK → ACTIVE → COMPLETED` (CANCELLED only before
ACTIVE). Slot deposits: `slot_deposit_multipliers` × contribution
(early/middle/late thirds; PRIVATE groups may choose FLAT_1X). ROTATIONAL
payouts: slot S is paid in cycle S; a cycle is settled at
`settlement_cutoff_utc` after `grace_period_hours`.

- Post-payout 1st miss: cover from deposit + `late_admin_fee_pesewas` fee,
  trust −15, chat alert, Paystack `charge_authorization` to replenish.
- Post-payout 2nd consecutive miss: `OPTED_OUT_DEFAULT`, remaining deposit
  swept to `GROUP_RESERVE`, trust = 0, wallet frozen, Ghana Card hash
  blacklisted from PUBLIC groups, slot enters takeover waitlist.
- Pre-payout 1st miss: covered from deposit, state `WARNING_DELINQUENT`.
- Pre-payout 2nd consecutive miss: `OPTED_OUT_PRE_PAYOUT`; refund
  `(paid + remaining deposit) − penalty bps` on replacement/completion.
- Each cycle: `group_reserve_buffer_bps` of each contribution → GROUP_RESERVE,
  refunded equally at COMPLETED. Payouts deduct `platform_payout_fee_bps`.

## 9. Paystack

Official REST endpoints used (all GHS, Mobile Money + cards; credentials read
live from `system_settings`): `POST /transaction/initialize`,
`GET /transaction/verify/:reference`, `POST /transaction/charge_authorization`,
`POST /transferrecipient`, `POST /transfer`, `GET /balance`, split payments
via subaccounts. Webhook `POST /webhooks/paystack` verifies
`x-paystack-signature` = HMAC-SHA512(secret, raw body) and is idempotent per
event id (`webhook_events` PK).

## 10. Bridge app surface (chat side)

Slash commands ( Apps-Engine `ISlashCommand`, all prefixed `/riqtit`):
`/riqtit` or `/riqtit status` (personal status card; opens the profile modal
when incomplete), `/riqtit create` (group creation modal → `POST /bridge/create-group`),
`/riqtit pay` (payment modal → `POST /bridge/pay-init`), `/riqtit admin`
(admins only; replies with the Control Plane link and registers an external
component pointing at `{APP_BASE_URL}/admin`). App settings: `Webhook Secret`
(§4). The app posts receipt cards via its own `IApi` endpoint (§4.2) and uses
`@riqtit/apps-engine` from the repository workspace (types renamed `Riqtit*`).
