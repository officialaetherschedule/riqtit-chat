# Riqtit Savings — API and Ledger Specification

**Version 1.0 — 31 December 2026**

This document is the synchronized technical reference for the Riqtit Savings
Engine: the FastAPI + PostgreSQL microservice (`services/riqtit-savings/`), its
chat bridge app, the admin control plane and the Paystack integration. It
matches `db/schema.sql` and the
[Integration Contract](INTEGRATION_CONTRACT.md) exactly. Operator-facing
walkthroughs live in the [Admin Operations Guide](ADMIN_OPERATIONS_GUIDE.md);
user-facing legal terms live in [Terms and Conditions](legal/TERMS_AND_CONDITIONS.md)
and the [Privacy Policy](legal/PRIVACY_POLICY.md).

---

## 1. Conventions

| Convention | Rule |
|---|---|
| **Money** | `BIGINT` minor units — pesewas (`1 GHS = 100 pesewas`). JSON fields carrying money are named `*_pesewas` and are integers. Never floats. Application code uses `decimal.Decimal` and integer minor units for exact arithmetic. |
| **Identity** | Users are identified by `chat_user_id` (the chat server's user id string) plus an internal user UUID. |
| **Timestamps** | ISO-8601 UTC strings in JSON. |
| **Branding** | The chat platform is called **Riqtit** everywhere. Env vars use the `CHAT_*` prefix. |
| **Error envelope** | JSON `{"error": "<CODE>", "detail": …}` (see §12). |

## 2. Environment Variables (`.env` — infrastructure only)

The `.env` holds server-level infrastructure pointers that cannot live inside
the database. Everything else is configured in the Admin Control Plane and
stored in the `system_settings` table (§9).

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL 16+ connection string (e.g. `postgresql+psycopg2://riqtit_savings:...@localhost:5433/riqtit_savings`) |
| `REDIS_URL` | Redis URL for Celery (`redis://localhost:6379/0`) |
| `CHAT_INTERNAL_URL` | Base URL of the Riqtit chat server (OAuth2 server + REST API) |
| `CHAT_OAUTH_CLIENT_ID` / `CHAT_OAUTH_CLIENT_SECRET` | OAuth app credentials registered in the chat server (Administration → Third-party login) |
| `MASTER_ENCRYPTION_KEY` | 32-byte base64 key. AES-256-GCM encrypts secrets in `system_settings`; the JWT signing key is derived from it via HKDF |
| `APP_BASE_URL` | Public HTTPS URL of this service (used for OAuth redirect + Paystack callbacks) |

## 3. Money Conventions

1. **Integer minor units only.** All monetary values are `BIGINT` pesewas
   (`1 GHS = 100 pesewas`). `FLOAT`/`DOUBLE PRECISION` are never used.
2. **No mutable balance columns.** Every account balance is derived strictly
   from `SUM(credit) - SUM(debit)` over `ledger_entries`. Nothing anywhere
   stores a running balance.
3. **Balanced transaction groups.** Every financial event inserts at least two
   `ledger_entries` rows sharing a `transaction_group_id`, where
   `SUM(debit) == SUM(credit)` in pesewas. A deferrable constraint trigger
   enforces this at commit (`ERR_UNBALANCED_LEDGER_GROUP`).
4. **Append-only ledger.** `UPDATE`/`DELETE` on `ledger_entries` are revoked
   from `PUBLIC` and blocked by a trigger (`ERR_LEDGER_IMMUTABLE`).
5. **Isolation.** All ledger writes run under `SERIALIZABLE` isolation.
6. **Ledger direction.** Liability accounts (`USER_DEPOSIT`, `USER_SAVINGS`,
   `GROUP_RESERVE`, `PLATFORM_REVENUE`, `MERCHANT`) carry positive balances as
   `credit − debit`. `ESCROW` is the asset mirror of funds currently held at
   Paystack — funds held equal total debits minus credits on `ESCROW`, which
   is what `POST /admin/api/reconciliation` compares against the live
   Paystack balance.

## 4. Chart of Accounts

Balances are always `SUM(credit) - SUM(debit)` over `ledger_entries`.

| Account code | Type | Meaning |
|---|---|---|
| `ESCROW` | asset | Funds currently held at Paystack (reconciles against Paystack balance) |
| `PLATFORM_REVENUE` | liability | Fees earned by the platform |
| `USER_DEPOSIT:<user_id>:<group_id>` | liability | A member's security-deposit balance in a group |
| `USER_SAVINGS:<user_id>` | liability | An individual's goal-savings balance |
| `GROUP_RESERVE:<group_id>` | liability | A group's 1% reserve buffer |
| `MERCHANT:<merchant_id>` | liability | Affiliate share owed to a partner merchant |

### 4.1 Canonical journal entries

Each event is one balanced `transaction_group_id`:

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

Every journal entry is linked to a `transactions` header row (kind, status,
unique `idempotency_key`, external reference, metadata) and, where a human or
admin caused it, is accompanied by an `audit_events` row.

## 5. Database Schema (PostgreSQL 16+)

All money is `BIGINT` pesewas. Balances are derived from `ledger_entries`; no
mutable balance columns anywhere. `ledger_entries` and `audit_events` are
append-only.

### 5.1 Platform, identity & configuration

**`schema_migrations`** — migration bookkeeping.

| Column | Type / constraint |
|---|---|
| `version` | `TEXT PRIMARY KEY` |
| `applied_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` |

**`users`** — one row per person, linked to the chat platform identity.

| Column | Type / constraint |
|---|---|
| `id` | `UUID PRIMARY KEY DEFAULT gen_random_uuid()` |
| `chat_user_id` | `TEXT NOT NULL UNIQUE` |
| `chat_username` | `TEXT` |
| `full_name` | `TEXT NOT NULL` |
| `email` | `TEXT` |
| `google_sub` | `TEXT` (Google OAuth subject identifier, when "Continue with Google" is used) |
| `date_of_birth` | `DATE` |
| `gender` | `TEXT CHECK (gender IN ('MALE','FEMALE','PREFER_NOT_TO_SAY'))` |
| `country_code` | `CHAR(2)` (ISO 3166-1 alpha-2) |
| `phone_e164` | `TEXT` (verified mobile, E.164) |
| `city_region` | `TEXT` (optional) |
| `profile_completed` | `BOOLEAN NOT NULL DEFAULT FALSE` |
| `wallet_frozen` | `BOOLEAN NOT NULL DEFAULT FALSE` |
| `trust_score` | `INT NOT NULL DEFAULT 100 CHECK (trust_score BETWEEN 0 AND 100)` |
| `ghana_card_hash` | `TEXT` (salted SHA-256 hash only — the raw number is never stored) |
| `created_at` / `updated_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` |

Constraints: **`users_adult_only`**
(`CHECK (date_of_birth IS NULL OR date_of_birth <= CURRENT_DATE - INTERVAL '18 years')`
— under-age birth dates can never be stored) and
`users_profile_complete_requires_fields` (a profile can only be marked
complete once `date_of_birth`, `gender`, `country_code` and `phone_e164` all
exist). Indexes: `chat_user_id`; partial index on `ghana_card_hash`.

**`system_settings`** — every operational setting (see §9). Secrets are stored
AES-256-GCM encrypted in `value_encrypted`.

| Column | Type / constraint |
|---|---|
| `key` | `TEXT PRIMARY KEY` |
| `value_type` | `TEXT NOT NULL CHECK (value_type IN ('string','int','bool','json','secret'))` |
| `value_text` / `value_int` / `value_json` | `TEXT` / `BIGINT` / `JSONB` |
| `value_encrypted` | `TEXT` (AES-256-GCM ciphertext for secrets) |
| `is_secret` | `BOOLEAN NOT NULL DEFAULT FALSE` |
| `description` | `TEXT` |
| `updated_by` | `UUID REFERENCES users(id)` |
| `updated_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` |

**`admin_user_roles`** — granular admin sub-roles.
`PRIMARY KEY (user_id, role)`; `role` ∈
(`SUPER_ADMIN`, `FINANCE_OPS`, `COMPLIANCE_KYC_OFFICER`, `SUPPORT_MODERATOR`);
`granted_by UUID REFERENCES users(id)`; `granted_at TIMESTAMPTZ NOT NULL`.
Any chat-platform `admin` automatically inherits Super Admin privileges via
OAuth/SSO role sync.

**`partner_merchants`** — approved redemption merchants.

| Column | Type / constraint |
|---|---|
| `id` | `UUID PRIMARY KEY DEFAULT gen_random_uuid()` |
| `name` | `TEXT NOT NULL` |
| `paystack_subaccount_code` | `TEXT NOT NULL UNIQUE` |
| `affiliate_split_bps` | `INT NOT NULL CHECK (affiliate_split_bps BETWEEN 300 AND 700)` (3%–7%) |
| `active` | `BOOLEAN NOT NULL DEFAULT TRUE` |
| `created_at` / `updated_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` |

### 5.2 Rotating savings groups

**`savings_groups`**

| Column | Type / constraint |
|---|---|
| `id` | `UUID PRIMARY KEY DEFAULT gen_random_uuid()` |
| `name` / `description` | `TEXT NOT NULL` / `TEXT` |
| `visibility` | `TEXT NOT NULL CHECK (visibility IN ('PRIVATE','PUBLIC'))` |
| `state` | `TEXT NOT NULL DEFAULT 'DRAFT' CHECK (state IN ('DRAFT','FUNDING_LOCK','ACTIVE','COMPLETED','CANCELLED'))` |
| `contribution_amount_pesewas` | `BIGINT NOT NULL CHECK (> 0)` |
| `cadence_days` | `INT NOT NULL CHECK (cadence_days >= 1)` |
| `deposit_policy` | `TEXT NOT NULL DEFAULT 'DYNAMIC_SCALED' CHECK (deposit_policy IN ('DYNAMIC_SCALED','FLAT_1X'))` |
| `target_members` | `INT NOT NULL CHECK (target_members BETWEEN 2 AND 100)` |
| `payout_schedule` | `TEXT NOT NULL DEFAULT 'ROTATIONAL' CHECK (payout_schedule IN ('ROTATIONAL'))` |
| `rule_hash` | `TEXT` (SHA-256 of canonical rules JSON, set on activation) |
| `settled_payout_cycles` / `current_cycle` | `INT NOT NULL DEFAULT 0` |
| `cycle_started_at` | `TIMESTAMPTZ` |
| `room_id` | `TEXT` (chat room for receipt cards) |
| `created_by` | `UUID NOT NULL REFERENCES users(id)` |
| `created_at` / `updated_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` |

**`group_memberships`** — one row per member per group.

| Column | Type / constraint |
|---|---|
| `id` | `UUID PRIMARY KEY DEFAULT gen_random_uuid()` |
| `group_id` / `user_id` | `UUID NOT NULL REFERENCES …` |
| `slot_number` | `INT NOT NULL` — `UNIQUE (group_id, slot_number)` |
| `security_deposit_pesewas` | `BIGINT NOT NULL DEFAULT 0` |
| `paid_contribution_count` | `INT NOT NULL DEFAULT 0` |
| `missed_post_payout_count` / `missed_pre_payout_count` | `INT NOT NULL DEFAULT 0` |
| `member_state` | `TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (member_state IN ('ACTIVE','WARNING_DELINQUENT','OPTED_OUT_DEFAULT','OPTED_OUT_PRE_PAYOUT','REPLACED'))` |
| `joined_at` / `left_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` / `TIMESTAMPTZ` |

Also `UNIQUE (group_id, user_id)` (a user holds at most one slot per group).

**`cycle_contributions`** — contributions actually paid.
`PRIMARY KEY (group_id, cycle, user_id)`; `amount_pesewas BIGINT NOT NULL
CHECK (> 0)`; `source TEXT NOT NULL DEFAULT 'PAYSTACK'`;
`paid_at TIMESTAMPTZ NOT NULL DEFAULT now()`.

**`slot_takeover_waitlist`** — members queued to take over a defaulted slot.
`id UUID PK`; `group_id`/`user_id` FKs; `position INT NOT NULL`;
`UNIQUE (group_id, user_id)`; `created_at`.

**`public_group_blacklist`** — Ghana Card hashes blacklisted from PUBLIC
groups after a default. `id UUID PK`; `user_id UUID NOT NULL REFERENCES
users(id)`; `ghana_card_hash TEXT NOT NULL` (`UNIQUE`); `reason TEXT`;
`created_at`.

### 5.3 Individual target savings

**`savings_goals`**

| Column | Type / constraint |
|---|---|
| `id` | `UUID PRIMARY KEY DEFAULT gen_random_uuid()` |
| `user_id` | `UUID NOT NULL REFERENCES users(id)` |
| `name` | `TEXT NOT NULL` |
| `target_pesewas` | `BIGINT NOT NULL CHECK (> 0)` |
| `state` | `TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (state IN ('ACTIVE','COMPLETED','WITHDRAWN','CANCELLED'))` |
| `target_date` | `DATE` (optional) |
| `completed_at` | `TIMESTAMPTZ` |
| `created_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` |

### 5.4 KYC / compliance

**`kyc_verifications`** — one record per user (`UNIQUE (user_id)`).
`ghana_card_hash TEXT NOT NULL` (salted SHA-256 hash only);
`status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN
('PENDING','APPROVED','REJECTED'))`; `reviewed_by UUID REFERENCES users(id)`;
`reviewed_at TIMESTAMPTZ`; `created_at`.

### 5.5 Ledger & audit (append-only)

**`transactions`** — journal header.

| Column | Type / constraint |
|---|---|
| `id` | `UUID PRIMARY KEY` (the `transaction_group_id` used by ledger rows) |
| `kind` | `TEXT NOT NULL` |
| `status` | `TEXT NOT NULL DEFAULT 'COMPLETED' CHECK (status IN ('COMPLETED','FAILED','REVERSED'))` |
| `idempotency_key` | `TEXT UNIQUE` |
| `external_ref` | `TEXT` (e.g. Paystack reference) |
| `meta` | `JSONB` |
| `created_by` | `UUID REFERENCES users(id)` |
| `created_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` |

**`ledger_entries`** — the double-entry lines. **Append-only.**

| Column | Type / constraint |
|---|---|
| `id` | `BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY` |
| `transaction_group_id` | `UUID NOT NULL REFERENCES transactions(id)` |
| `account_code` | `TEXT NOT NULL` |
| `direction` | `TEXT NOT NULL CHECK (direction IN ('DEBIT','CREDIT'))` |
| `amount_pesewas` | `BIGINT NOT NULL CHECK (amount_pesewas > 0)` |
| `ref_type` / `ref_id` | `TEXT` / `UUID` |
| `memo` | `TEXT` |
| `created_by` | `UUID REFERENCES users(id)` |
| `created_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` |

`REVOKE UPDATE, DELETE ON ledger_entries FROM PUBLIC;` — plus the immutability
trigger below. Indexes: `transaction_group_id`, `account_code`.

**`audit_events`** — every user action, admin config edit, signup, profile
completion, rule creation, state transition, webhook payload, cron execution,
deduction, opt-out and payout. **Append-only.**

| Column | Type / constraint |
|---|---|
| `id` | `BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY` |
| `actor_id` | `UUID` |
| `actor_type` | `TEXT NOT NULL DEFAULT 'USER' CHECK (actor_type IN ('USER','ADMIN','SYSTEM','BRIDGE','PAYSTACK'))` |
| `action` | `TEXT NOT NULL` |
| `entity_type` / `entity_id` | `TEXT` / `TEXT` |
| `ip_address` / `user_agent` | `TEXT` |
| `before_state` / `after_state` | `JSONB` |
| `created_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` |

`REVOKE UPDATE, DELETE ON audit_events FROM PUBLIC;` — plus the immutability
trigger below. Indexes: `created_at DESC`, `action`, `actor_id`.

### 5.6 Payments & payouts

**`webhook_events`** — inbound provider events; the `id` PRIMARY KEY is the
provider's event id, which enforces webhook idempotency.

| Column | Type / constraint |
|---|---|
| `id` | `TEXT PRIMARY KEY` (provider event id) |
| `source` | `TEXT NOT NULL DEFAULT 'PAYSTACK'` |
| `event_type` | `TEXT` |
| `payload` | `JSONB NOT NULL` |
| `signature` | `TEXT` |
| `status` | `TEXT NOT NULL DEFAULT 'RECEIVED' CHECK (status IN ('RECEIVED','PROCESSED','DUPLICATE','INVALID_SIGNATURE','ERROR'))` |
| `error` | `TEXT` |
| `received_at` / `processed_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` / `TIMESTAMPTZ` |

**`payout_queue`** — every disbursement to a member or merchant.

| Column | Type / constraint |
|---|---|
| `id` | `UUID PRIMARY KEY DEFAULT gen_random_uuid()` |
| `group_id` / `goal_id` | `UUID REFERENCES savings_groups(id)` / `UUID REFERENCES savings_goals(id)` |
| `cycle` | `INT` |
| `recipient_user_id` | `UUID NOT NULL REFERENCES users(id)` |
| `merchant_id` | `UUID REFERENCES partner_merchants(id)` |
| `recipient_code` | `TEXT` (Paystack transfer recipient code) |
| `amount_pesewas` | `BIGINT NOT NULL CHECK (> 0)` |
| `fee_pesewas` | `BIGINT NOT NULL DEFAULT 0` |
| `status` | `TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','PROCESSING','COMPLETED','FAILED','ON_HOLD','CANCELLED'))` |
| `idempotency_key` | `TEXT UNIQUE` (makes admin retries safe) |
| `paystack_transfer_code` / `paystack_otp_url` | `TEXT` |
| `needs_approval` | `BOOLEAN NOT NULL DEFAULT FALSE` |
| `approved_by` | `UUID REFERENCES users(id)` |
| `retry_count` / `last_error` | `INT NOT NULL DEFAULT 0` / `TEXT` |
| `created_at` / `updated_at` | `TIMESTAMPTZ NOT NULL DEFAULT now()` |

Indexed on `status`.

### 5.7 Database triggers and guards

| Name | Fires on | Effect |
|---|---|---|
| `trg_ledger_immutable` | `BEFORE UPDATE OR DELETE ON ledger_entries` (function `riqtit_ledger_immutable`) | Raises **`ERR_LEDGER_IMMUTABLE`** — ledger rows can never be edited or deleted. Combined with `REVOKE UPDATE, DELETE FROM PUBLIC`. |
| `trg_ledger_group_balanced` | `AFTER INSERT ON ledger_entries` — `CONSTRAINT TRIGGER`, `DEFERRABLE INITIALLY DEFERRED` (function `riqtit_ledger_group_balanced`) | At commit, sums debits vs credits per `transaction_group_id`; raises **`ERR_UNBALANCED_LEDGER_GROUP`** if `SUM(debit) <> SUM(credit)`. |
| `trg_audit_immutable` | `BEFORE UPDATE OR DELETE ON audit_events` (function `riqtit_audit_immutable`) | Raises **`ERR_AUDIT_IMMUTABLE`** — audit rows can never be edited or deleted. Combined with `REVOKE UPDATE, DELETE FROM PUBLIC`. |
| `trg_active_group_rules_locked` | `BEFORE UPDATE ON savings_groups` (function `riqtit_active_group_rules_locked`) | If the old state is `ACTIVE` and `contribution_amount_pesewas`, `cadence_days`, `deposit_policy`, `target_members`, `payout_schedule` or `visibility` would change, raises **`ERR_ACTIVE_GROUP_RULES_LOCKED`**. |
| `trg_active_group_delete_forbidden` | `BEFORE DELETE ON savings_groups` (function `riqtit_active_group_delete_forbidden`) | Raises **`ERR_ACTIVE_GROUP_DELETE_FORBIDDEN`** while the group's state is `FUNDING_LOCK` or `ACTIVE`; deletion only becomes possible after the group has reached `COMPLETED` (all payout cycles settled) or `CANCELLED`/`DRAFT`. |
| `users_adult_only` | `CHECK` constraint on `users` | Rejects any `date_of_birth` less than 18 years in the past — under-age dates can never be stored. (API level mirrors this with `403 ERR_UNDERAGE_USER_FORBIDDEN`.) |
| `trg_touch_updated_at` | `BEFORE UPDATE ON users`, `savings_groups`, `payout_queue` (function `riqtit_touch_updated_at`) | Maintenance: sets `updated_at := now()`. |

## 6. Human API (browser / app webview)

Authentication is a **JWT session cookie** issued after chat-platform OAuth2
single sign-on. Errors use the envelope `{"error": "<CODE>", "detail": …}`
(§12). All financial endpoints require `profile_completed = TRUE` and the 18+
gate; frozen wallets receive `403 ERR_WALLET_FROZEN`.

| Method & path | Request | Response / behaviour |
|---|---|---|
| `GET /auth/login` | — | Redirects to `{CHAT_INTERNAL_URL}/oauth/authorize?response_type=code&client_id=…&redirect_uri={APP_BASE_URL}/auth/callback&state=…` |
| `GET /auth/callback` | OAuth `code` | Exchanges code (`client_secret_post`), reads `/oauth/userinfo` + `/api/v1/me` (roles) via the user token, syncs admin role, sets session cookie, redirects to `/admin` (admins) or `/me` |
| `GET /auth/logout` | — | Clears the session cookie |
| `GET /me` | — | Current user's profile and summary |
| `GET /me/profile` | — | Profile read |
| `PUT /me/profile` | Profile fields (§6.1) | Profile update; enforces the 18+ gate (`403 ERR_UNDERAGE_USER_FORBIDDEN`) and only permits the fields in §6.1 |
| `POST /savings/goals` | `{"name", "target_pesewas", "target_date"?}` | Creates an individual savings goal |
| `GET /savings/goals` | — | Lists the user's goals |
| `POST /savings/goals/<id>/deposit` | `{"amount_pesewas"}` | `{"authorization_url", "reference"}` — starts a Paystack collection |
| `POST /savings/goals/<id>/withdraw` | withdrawal request | Early withdrawal with penalty per §4.1; net amount disbursed |
| `POST /groups` | Group rules | Creates a group (DRAFT) |
| `GET /groups` | — | Lists groups |
| `GET /groups/<id>` | — | Group detail incl. locked rules and `rule_hash` |
| `POST /groups/<id>/join` | — | Join + slot assignment + security-deposit invoice |
| `POST /groups/<id>/activate` | — | Creator-only: `FUNDING_LOCK → ACTIVE`, computes `rule_hash`, posts the `GROUP_ACTIVATED` receipt card |
| `POST /groups/<id>/leave` | — | Opt-out per the state machine (§11) |
| `GET /legal/terms` | — | Renders [TERMS_AND_CONDITIONS.md](legal/TERMS_AND_CONDITIONS.md) |
| `GET /legal/privacy` | — | Renders [PRIVACY_POLICY.md](legal/PRIVACY_POLICY.md) |

### 6.1 Profile & age gate (mandatory fields)

Before any financial endpoint (including all bridge financial routes), every
signup — including Google OAuth signups — must provide:

| Field | Rules |
|---|---|
| `full_name` | Legal first and last name |
| `date_of_birth` | Strict `age >= 18` at signup — API `403 ERR_UNDERAGE_USER_FORBIDDEN`; DB `users_adult_only` CHECK |
| `gender` | `MALE` \| `FEMALE` \| `PREFER_NOT_TO_SAY` |
| `country_code` | ISO 3166-1 alpha-2 (e.g. `GH`) |
| `phone_e164` | Verified mobile number (e.g. `+233…`), required for Mobile Money rails |
| `city_region` | Optional |

Until `profile_completed = TRUE`, financial endpoints return
`428 {"error":"ERR_PROFILE_INCOMPLETE","missing_fields":[…]}` listing exactly
the missing fields.

## 7. Machine Auth — Savings Service ↔ Bridge App

All requests between the two services (either direction) are signed with
**HMAC-SHA256** using a shared secret configured on both sides:
`bridge_webhook_secret` in `system_settings`, and the bridge app setting
**"Webhook Secret"** in the chat admin UI — the same value.

Headers on every signed request:

```
x-riqtit-signature: <hex hmac-sha256(secret, timestamp + "." + raw_body)>
x-riqtit-timestamp: <unix seconds>; reject if |now - ts| > 300
```

Requests from the bridge to the service additionally carry
`x-riqtit-user-id: <chat_user_id>` (the acting chat user) — the service
resolves/marks that user; the bridge itself never sees tokens.

### 7.1 Bridge → service (bridge API, prefix `/bridge`, all HMAC-signed)

| Method & path | Body | Response |
|---|---|---|
| `POST /bridge/profile-status` | `{"chat_user_id": "…"}` | `200 {"user_exists": bool, "profile_completed": bool, "missing_fields": ["date_of_birth", …], "eligible": bool}` |
| `POST /bridge/complete-profile` | `{"chat_user_id","full_name","date_of_birth","gender","country_code","phone_e164","city_region"?}` | `200 {"ok": true}` / `403 {"error":"ERR_UNDERAGE_USER_FORBIDDEN"}` / `422` |
| `POST /bridge/create-group` | `{"chat_user_id","name","visibility","contribution_amount_pesewas","cadence_days","deposit_policy","target_members","room_id"}` | `201 {"group_id","state","slot_number","security_deposit_pesewas"}` |
| `POST /bridge/groups/<group_id>/join` | `{"chat_user_id","room_id"?}` | `200 {"slot_number","security_deposit_pesewas"}` |
| `POST /bridge/pay-init` | `{"chat_user_id","purpose":"CONTRIBUTION"\|"GOAL_DEPOSIT"\|"SECURITY_DEPOSIT","group_id"?,"goal_id"?,"amount_pesewas"}` | `200 {"authorization_url","reference","access_code"}` |
| `GET /bridge/status` | query `chat_user_id`, optional `group_id` | `200 {"profile":{…},"groups":[{…}],"goals":[{…}]}` |

Financial routes additionally enforce profile completion for the acting user:
`428 {"error":"ERR_PROFILE_INCOMPLETE","missing_fields":[…]}`.

### 7.2 Service → bridge — receipt card payload

The bridge registers a chat App API endpoint at
`POST {CHAT_INTERNAL_URL}/api/apps/public/riqtit-bridge/receipts`
(actual mount path per the Apps-Engine `IApi`), HMAC-signed per §7, body:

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

| Field | Contract |
|---|---|
| `type` | One of the five receipt types above. |
| `group_id` / `room_id` | The group and the chat room the card must be posted into (`room_id` captured at group creation). |
| `occurred_at` | ISO-8601 UTC timestamp of the event. |
| `actor_user_id` | The acting `chat_user_id`, or `null` for system actions. |
| `title` | Card title — `"Riqtit Savings Receipt"`. |
| `fields` | Ordered label/value pairs rendering the receipt's line items. |
| `rule_hash` | **GROUP_ACTIVATED only**: SHA-256 hex of the canonical rules JSON. |
| `rules` | **GROUP_ACTIVATED only**: the full canonical rules JSON the hash was computed over. |

The bridge renders this as a **system receipt card** (a blockkit message sent
by the app; app messages are by design uneditable by users) in `room_id`. For
`GROUP_ACTIVATED` the card includes the `rule_hash` proof and the full rules
table. The five receipt types correspond exactly to the events that post them:
group activation, contribution payment, deposit deduction (missed-payment
cover/late fee), member opt-out, and payout disbursement.

## 8. Admin Control Plane API

Pages (HTML): `/admin`, `/admin/settings`, `/admin/payouts`, `/admin/groups`,
`/admin/groups/<id>`, `/admin/merchants`, `/admin/kyc`, `/admin/audit`. All
`/admin/api/*` endpoints require the session cookie **and** the admin role
(chat `admin` ⇒ Super Admin; sub-roles per §5.1). Full operating instructions:
[Admin Operations Guide](ADMIN_OPERATIONS_GUIDE.md).

| Method & path | Notes |
|---|---|
| `GET /admin/api/telemetry` | `{"escrow_float_pesewas", "locked_deposits_pesewas", "available_deposits_pesewas", "platform_revenue_pesewas", "reserve_pesewas", "payouts_pending", "payouts_failed"}` |
| `GET /admin/api/settings` | All settings; secrets masked as `"__SET__"` |
| `PUT /admin/api/settings/<key>` | `{"value": …}`; writes audit; secrets stored encrypted |
| `POST /admin/api/settings/test-paystack` | Calls Paystack balance with current keys → `{"ok", "mode", "message"}` |
| `GET /admin/api/payouts?status=` | Payout queue rows |
| `POST /admin/api/payouts/<id>/retry` | Idempotent retry (uses the row's `idempotency_key`) |
| `POST /admin/api/payouts/<id>/approve` · `/hold` | High-value sign-off |
| `POST /admin/api/payouts/pause` · `/resume` | Global auto-payout toggle (writes `auto_payout_enabled` + audit) |
| `GET /admin/api/groups` · `GET /admin/api/groups/<id>` | Oversight incl. `rule_hash`, misses, waitlists |
| `POST /admin/api/users/<id>/freeze` · `/unfreeze` | Wallet freeze (frozen users get `403 ERR_WALLET_FROZEN`) |
| `GET /admin/api/merchants` · `POST /admin/api/merchants` · `PUT /admin/api/merchants/<id>` | Paystack subaccount code + `affiliate_split_bps` 300–700 |
| `GET /admin/api/kyc` · `POST /admin/api/kyc/<id>/approve` · `/reject` | KYC queue (Ghana Card hashes only) |
| `GET /admin/api/audit?action=&actor_id=&from=&to=&export=json\|csv` | Audit explorer + CSV/JSON export |
| `POST /admin/api/reconciliation` | Paystack balance vs `ESCROW` ledger balance |

### 8.1 `system_settings` keys (all live-editable)

| Key | Type / values |
|---|---|
| `paystack_mode` | `TEST` \| `LIVE` |
| `paystack_public_key` | secret |
| `paystack_secret_key` | secret |
| `paystack_webhook_secret` | secret |
| `bridge_webhook_secret` | secret |
| `auto_payout_enabled` | bool |
| `payout_schedule_mode` | `INSTANT_ON_POT_FULL` \| `SCHEDULED_TIME_GMT` \| `MANUAL_ADMIN_APPROVAL_ABOVE_THRESHOLD` |
| `manual_approval_threshold_pesewas` | int (default 5,000,000 = GHS 50,000.00) |
| `settlement_cutoff_utc` | string `HH:MM` (default `23:59`) |
| `grace_period_hours` | int (default `24`) |
| `platform_payout_fee_bps` | int (default `200` = 2.00%) |
| `group_reserve_buffer_bps` | int (default `100` = 1.00%) |
| `late_admin_fee_pesewas` | int (default `1000` = GHS 10.00) |
| `pre_payout_early_exit_penalty_bps` | int (default `1000` = 10.00%) |
| `instant_payout_express_fee_pesewas` | int (default `1000` = GHS 10.00) |
| `slot_deposit_multipliers` | json `{"early": 2.5, "middle": 1.5, "late": 1.0}` |
| `public_groups_enabled` / `private_groups_enabled` / `individual_savings_enabled` | bool feature flags |

## 9. Paystack Integration Surface

The service uses the official Paystack SDK exclusively; credentials are read
**live** from `system_settings` (switching `paystack_mode`/keys takes effect
immediately — no restarts). All transactions are `GHS`; collections support
Mobile Money (MTN MoMo, Telecel Cash, ATMoney) and cards, extensible by
`country_code`.

| Paystack endpoint | Used for |
|---|---|
| `POST /transaction/initialize` | Starting a collection: contributions, security deposits, goal deposits (`/bridge/pay-init`, `POST /savings/goals/<id>/deposit`) → `authorization_url`, `reference`, `access_code`. Stores the `authorization_code` for recurring auto-debit mandates. |
| `GET /transaction/verify/:reference` | Verifying a collection before crediting the ledger. |
| `POST /transaction/charge_authorization` | Charging a stored authorization — used automatically to replenish a security deposit after a covered missed payment. |
| `POST /transferrecipient` | Creating transfer recipients for payouts. |
| `POST /transfer` | Initiating payouts/auto-payouts (queue rows carry `paystack_transfer_code` / `paystack_otp_url`; retries keyed by `idempotency_key`). |
| `GET /balance` | "Test Paystack Connection" button and reconciliation (`POST /admin/api/reconciliation`). |
| Split payments via subaccounts | 0%-user-fee merchant redemptions disbursed to a merchant's `paystack_subaccount_code` with the merchant's 3%–7% affiliate share tracked in `MERCHANT:<merchant_id>`. |

### 9.1 Webhook handler — `POST /webhooks/paystack`

1. **Signature verification.** The `x-paystack-signature` header must equal
   `HMAC-SHA512(paystack_webhook_secret, raw_body)`; anything else is recorded
   in `webhook_events` with status `INVALID_SIGNATURE` and rejected.
2. **Idempotency.** The provider event id is the `webhook_events` PRIMARY KEY.
   A replayed event is recorded as `DUPLICATE` and never re-applied to the
   ledger.
3. **Ledger write.** A verified `charge.success` deposits per §4.1
   (D `ESCROW` X → C `USER_DEPOSIT`/`USER_SAVINGS` X) inside one balanced,
   `SERIALIZABLE` transaction; the `transactions.idempotency_key` prevents
   double-crediting even across concurrent webhook deliveries.
4. **Audit.** Every webhook payload is stored in `webhook_events.payload` and
   logged to `audit_events` (actor type `PAYSTACK`).

## 10. Settlement State Machine & Fee Math

### 10.1 Group lifecycle

```
DRAFT  →  FUNDING_LOCK  →  ACTIVE  →  COMPLETED
                ↘ CANCELLED (only before ACTIVE)
```

- **Rule Lock.** On `ACTIVE` transition the service computes
  `rule_hash = SHA256(canonical_json(rules))` over
  `contribution_amount_pesewas`, `cadence_days`, `deposit_policy`,
  `target_members`, `payout_schedule`, `visibility`, and posts a pinned,
  uneditable `GROUP_ACTIVATED` receipt card (§7.2) in the group's chat room.
  From then on the rules cannot change (`ERR_ACTIVE_GROUP_RULES_LOCKED`) and
  the group cannot be deleted while `FUNDING_LOCK`/`ACTIVE`
  (`ERR_ACTIVE_GROUP_DELETE_FORBIDDEN`); deletion only becomes possible after
  `COMPLETED` (all cycles settled) / `CANCELLED` / `DRAFT`.
- **Rotation.** Payouts are `ROTATIONAL`: slot *S* is paid in cycle *S*;
  exactly one member is paid per cycle. A cycle is settled by the Celery
  settlement worker at `settlement_cutoff_utc` (default `23:59` UTC) once
  `grace_period_hours` (default `24`) have elapsed since the cycle closed.

### 10.2 Slot-based security deposits

`security_deposit = multiplier(slot) × contribution_amount_pesewas`, where
slots are divided into early/middle/late thirds of `target_members`:

| Slot band | `slot_deposit_multipliers` key | Default multiplier |
|---|---|---|
| Early slots (first third) | `early` | **2.5×** |
| Middle slots (middle third) | `middle` | **1.5×** |
| Late slots (final third) | `late` | **1.0×** |

`deposit_policy` is `DYNAMIC_SCALED` (multipliers above) or `FLAT_1X`
(private groups only: every slot posts 1×).

*Example:* contribution GHS 100.00 (10,000 pesewas), 12-member group →
slots 1–4 deposit GHS 250.00; slots 5–8 deposit GHS 150.00; slots 9–12
deposit GHS 100.00. A private `FLAT_1X` group: every slot deposits
GHS 100.00.

### 10.3 Per-cycle reserve buffer

For every contribution received, `B = contribution ×
group_reserve_buffer_bps / 10,000` (default 1%) is moved from the member's
deposit account into the group's reserve:

> D `USER_DEPOSIT:<u>:<g>` B → C `GROUP_RESERVE:<g>` B

At `COMPLETED`, the unused reserve R is refunded **equally** to the members:

> D `GROUP_RESERVE:<g>` R → C `USER_DEPOSIT:<u>:<g>` r (per member)

### 10.4 Payouts and the platform fee

For a payout where the recipient's gross cycle entitlement is *A + F*:

> D `USER_DEPOSIT:<u>:<g>` A+F → C `ESCROW` A, C `PLATFORM_REVENUE` F

with `F = (A + F) × platform_payout_fee_bps / 10,000` (default 2%) — the fee
is deducted from the payout; the member receives the net amount *A* via
Paystack transfer.

*Example:* cycle pot GHS 1,000.00 (10 members × GHS 100.00). Fee = 2% =
GHS 20.00 → debit recipient deposit 100,000 pesewas; credit `ESCROW` 98,000
(GHS 980.00 paid out); credit `PLATFORM_REVENUE` 2,000.

### 10.5 Missed payments — post-payout (member already received their payout)

| Event | Automated consequences |
|---|---|
| **1st miss** | The missed `contribution_amount` is covered from the member's security deposit; **late admin fee** `late_admin_fee_pesewas` (default GHS 10.00 → 1,000 pesewas) debited: D `USER_DEPOSIT:<u>:<g>` L → C `PLATFORM_REVENUE` L; **trust score −15**; a `DEPOSIT_DEDUCTED` alert receipt is posted to the group room; Paystack `charge_authorization` is triggered to replenish the deposit to its required level. |
| **2nd consecutive miss** | Member state → `OPTED_OUT_DEFAULT`; **remaining deposit swept**: D `USER_DEPOSIT:<u>:<g>` R → C `GROUP_RESERVE:<g>` R; `trust_score = 0`; `wallet_frozen = TRUE`; the member's Ghana Card hash is written to `public_group_blacklist` (blocked from PUBLIC groups); the slot enters the slot-takeover waitlist; `MEMBER_OPTED_OUT` receipt posted. |

### 10.6 Missed payments — pre-payout (member has not yet been paid)

| Event | Automated consequences |
|---|---|
| **1st miss** | Covered from the member's security deposit (same late-fee entry as §10.5); member state → `WARNING_DELINQUENT`. |
| **2nd consecutive miss** | Member state → `OPTED_OUT_PRE_PAYOUT`. On slot replacement (takeover) or group completion the member is refunded `(paid_contributions + remaining_deposit) − P`, where the penalty `P = (paid_contributions + remaining_deposit) × pre_payout_early_exit_penalty_bps / 10,000` (default 10%) is paid into the group reserve: D `USER_DEPOSIT:<u>:<g>` P → C `GROUP_RESERVE:<g>` P. |

A miss is *consecutive* only if the immediately preceding cycle was also
missed; an on-time payment resets the counters
(`missed_post_payout_count` / `missed_pre_payout_count`).

### 10.7 Individual early withdrawal

Withdrawing from an `ACTIVE` goal before completion pays out the requested
amount and charges the disclosed early-withdrawal penalty:

> D `USER_SAVINGS:<u>` A+P → C `ESCROW` A, C `PLATFORM_REVENUE` P

### 10.8 Merchant split disbursement

A partner-merchant redemption disburses the user amount *A* and the
merchant's affiliate cut *S* (`affiliate_split_bps` 300–700, i.e. 3%–7%):

> D `USER_DEPOSIT:<u>:<g>` A+S → C `ESCROW` A, C `MERCHANT:<m>` S

The user pays **no platform fee** on merchant redemptions; the affiliate cut
is settled through Paystack split payments to the merchant's subaccount.

### 10.9 Auto-payout modes and express fee

`payout_schedule_mode` governs release when `auto_payout_enabled = TRUE`:

| Mode | Behaviour |
|---|---|
| `INSTANT_ON_POT_FULL` | Payout initiated as soon as the cycle pot is full; the optional `instant_payout_express_fee_pesewas` (default GHS 10.00) applies to the instant disbursement. |
| `SCHEDULED_TIME_GMT` | Payouts released at the configured schedule time. |
| `MANUAL_ADMIN_APPROVAL_ABOVE_THRESHOLD` | Payouts above `manual_approval_threshold_pesewas` (default GHS 50,000.00) are created with `needs_approval = TRUE` and wait in `ON_HOLD` for admin approve/hold. |

Admin `pause` sets `auto_payout_enabled = FALSE` globally; `resume` restores
it. Failed transfers can be retried idempotently from the queue
(`POST /admin/api/payouts/<id>/retry`).

## 11. Bridge App Surface (chat side)

Slash commands (Apps-Engine `ISlashCommand`, all prefixed `/riqtit`):

| Command | Behaviour |
|---|---|
| `/riqtit` or `/riqtit status` | Personal status card; opens the profile-completion modal when the profile is incomplete |
| `/riqtit create` | Group-creation modal → `POST /bridge/create-group` |
| `/riqtit pay` | Payment modal → `POST /bridge/pay-init` |
| `/riqtit admin` | Admins only — replies with the Control Plane link and registers an external component pointing at `{APP_BASE_URL}/admin` |

App settings: **Webhook Secret** (the same value as `bridge_webhook_secret`).
The app posts receipt cards via its own `IApi` endpoint (§7.2) and is built on
the repository workspace's `@riqtit/apps-engine` (types `Riqtit*`).

## 12. Error Codes

Errors are JSON `{"error": "<CODE>", "detail": …}`.

| Code | HTTP | Raised by |
|---|---|---|
| `ERR_UNDERAGE_USER_FORBIDDEN` | 403 | Profile completion/update with `age < 18` (mirrored by the DB `users_adult_only` CHECK) |
| `ERR_PROFILE_INCOMPLETE` | 428 | Any financial endpoint while `profile_completed = FALSE`; `missing_fields` lists the exact gaps |
| `ERR_WALLET_FROZEN` | 403 | Any financial endpoint for a user with `wallet_frozen = TRUE` |
| `ERR_NOT_FOUND` | 404 | Missing resource |
| `ERR_FORBIDDEN` | 403 | Missing permission (e.g. non-creator calling `/groups/<id>/activate`, non-admin on `/admin/api/*`) |
| `ERR_UNBALANCED_LEDGER_GROUP` | 500 (DB exception) | `trg_ledger_group_balanced` — a transaction group whose debits ≠ credits at commit |
| `ERR_LEDGER_IMMUTABLE` | 500 (DB exception) | `trg_ledger_immutable` — any attempted `UPDATE`/`DELETE` on `ledger_entries` |
| `ERR_ACTIVE_GROUP_RULES_LOCKED` | 500 (DB exception) | `trg_active_group_rules_locked` — rule change on an `ACTIVE` group |
| `ERR_ACTIVE_GROUP_DELETE_FORBIDDEN` | 500 (DB exception) | `trg_active_group_delete_forbidden` — delete of a `FUNDING_LOCK`/`ACTIVE` group |
| `ERR_AUDIT_IMMUTABLE` | 500 (DB exception) | `trg_audit_immutable` — any attempted `UPDATE`/`DELETE` on `audit_events` |

Bridge-specific responses: `403 {"error":"ERR_UNDERAGE_USER_FORBIDDEN"}` and
`422` on `POST /bridge/complete-profile`; `428 {"error":"ERR_PROFILE_INCOMPLETE","missing_fields":[…]}`
on bridge financial routes. Machine requests with a bad/mistimed signature
are rejected before any business logic runs (HMAC-SHA256, ±300 s window, §7).
