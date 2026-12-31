# Riqtit Savings Engine

Rotating savings groups (digital susu / ROSCA) and individual goal savings,
mounted on the Riqtit chat platform as an **isolated FinTech microservice**.

The chat platform's MongoDB, messaging, voice notes, file sharing and video
calls are **untouched** — the savings engine runs beside them with its own
PostgreSQL database, reached from the chat side only through a sandboxed
Apps-Engine bridge app (`apps/riqtit-bridge/`) and OAuth2 single sign-on.

```
┌────────────────────┐        OAuth2 SSO (login, roles)
│  Riqtit chat        │◄──────────────────────────────►┌──────────────────────┐
│  platform (Meteor)  │                                 │ Riqtit Savings Engine │
│  MongoDB — UNTOUCHED│        HMAC-SHA256 receipts     │ FastAPI + PostgreSQL  │
│  apps/riqtit-bridge ├────────────────────────────────►│ double-entry ledger   │
│  (Apps-Engine app)  │        signed bridge API        │ Redis + Celery        │
└────────────────────┘                                 └──────────┬───────────┘
                                                                  │ GHS, integer pesewas
                                                                  ▼
                                                          Paystack (MoMo + cards)
```

## Architecture

| Layer | Choice |
|---|---|
| API | Python 3.11+ / FastAPI, sessions as httpOnly JWT cookies |
| Financial DB | PostgreSQL 16+ — `SERIALIZABLE` writes, all money `BIGINT` pesewas |
| Ledger | Append-only double-entry: balances are **derived** (`SUM(credit) − SUM(debit)`), never stored. `UPDATE`/`DELETE` raise `ERR_LEDGER_IMMUTABLE`; every transaction group is verified balanced by a deferred DB constraint |
| Audit | `audit_events` is append-only too; every user, admin, system, webhook and cron action is recorded with before/after state |
| Workers | Redis + Celery beat: hourly settlement sweep, payout-queue processing every 10 minutes |
| Payments | Paystack (GHS; Mobile Money and cards). **No official Paystack Python SDK exists** — the client in `app/paystack.py` wraps Paystack's official documented REST contract (initialize, verify, charge_authorization, transferrecipient, transfer, balance) over verified TLS, with Paystack's documented HMAC-SHA512 webhook verification |
| Bridge | `RiqtitBridgeApp` — Apps-Engine TypeScript app (see its README) exposing `/riqtit` slash commands, the profile modal, an in-app admin sidebar component, and the receipt-card endpoint |

**Database-enforced guarantees** (not just app logic):

- `ERR_LEDGER_IMMUTABLE` — ledger rows can never be updated or deleted
- `ERR_UNBALANCED_LEDGER_GROUP` — a transaction group that does not balance cannot commit
- `ERR_AUDIT_IMMUTABLE` — audit rows can never be updated or deleted
- `ERR_ACTIVE_GROUP_RULES_LOCKED` — once a group is `ACTIVE`, its rules are frozen
- `ERR_ACTIVE_GROUP_DELETE_FORBIDDEN` — an active rotating group cannot be deleted
- `users_adult_only` — a birth date under 18 years can never be stored

Full details: [`docs/INTEGRATION_CONTRACT.md`](docs/INTEGRATION_CONTRACT.md) (the
contract every component implements), [`docs/API_AND_LEDGER_SPEC.md`](docs/API_AND_LEDGER_SPEC.md),
[`docs/ADMIN_OPERATIONS_GUIDE.md`](docs/ADMIN_OPERATIONS_GUIDE.md).

## Quick start (Docker Compose)

```bash
cd services/riqtit-savings
export POSTGRES_PASSWORD=change-me
export CHAT_INTERNAL_URL=https://chat.example.com        # your Riqtit chat deployment
export CHAT_OAUTH_CLIENT_ID=...                          # OAuth app created in the chat admin
export CHAT_OAUTH_CLIENT_SECRET=...
export MASTER_ENCRYPTION_KEY=$(python3 -c "import base64,os;print(base64.b64encode(os.urandom(32)).decode())")
export APP_BASE_URL=https://savings.example.com
docker compose up -d --build
```

The API serves on port 8000 (`/docs` for OpenAPI, `/admin` for the Control
Plane, `/legal/terms` and `/legal/privacy` for the legal documents).

### Chat-side wiring

1. In the chat server admin: **Administration → Third-party login** — create
   an OAuth app with redirect URI `{APP_BASE_URL}/auth/callback`; put its
   client id/secret in the env above.
2. Build and install the bridge app (`apps/riqtit-bridge/` — see its README),
   then in its app settings paste the same webhook secret you set below.
3. Any user holding the chat `admin` role becomes a **Riqtit Super Admin**
   automatically on first login (spec §3.1 role sync).

### Plug-and-Play Paystack activation (zero code edits, zero restarts)

1. Sign in to `/admin` with a chat-admin account → **Settings**.
2. Paste your Paystack **TEST** keys (`paystack_public_key`,
   `paystack_secret_key`, `paystack_webhook_secret`) and press
   **Test Paystack Connection** — it calls Paystack's balance endpoint live
   and reports success or the exact error.
3. Add `https://{APP_BASE_URL}/webhooks/paystack` in your Paystack dashboard
   webhook settings, make a test Mobile Money payment, and watch the
   `CONTRIBUTION_PAID` receipt appear in the group's chat room.
4. Flip `paystack_mode` to `LIVE` and paste your live keys — collections and
   auto-payouts are live immediately.
5. Set `bridge_webhook_secret` and mirror it into the bridge app's
   "Webhook Secret" setting so receipt cards flow.

Everything else — fees (2% payout, 1% reserve buffer, GHS 10 late fee, 10%
early-exit penalty), payout modes, thresholds, feature flags, slot multipliers
— is configured live on the same page and written to the immutable audit log
on every change. Defaults are seeded by the migration in
[`app/migrate.py`](app/migrate.py).

## Local development and tests

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env                 # then fill the values
ENV=test .venv/bin/python -m pytest  # 44 tests against real PostgreSQL
ENV=dev .venv/bin/uvicorn app.main:app --reload          # API
.venv/bin/celery -A app.settlement.tasks worker           # settlement + payouts
.venv/bin/celery -A app.settlement.tasks beat             # schedules
```

The test suite proves the zero-loss guarantees end to end: balanced ledger
groups (including a raw-SQL attempt that the deferred constraint rejects at
commit), replayed Paystack webhooks never double-credit, under-18 signups
fail at both the API and the database, active-group rule edits and deletions
raise the DB exceptions, and the full settlement state machine (pre-payout
cover, post-payout miss + late fee + trust reduction, default sweep +
wallet freeze + blacklist, reserve buffer accrual and equal refund at
completion) keeps the escrow asset equal to the net of all liabilities after
every step.

## What is intentionally NOT here

- No modification to any chat-platform file outside `apps/riqtit-bridge/`
  (a new, self-contained directory excluded from the JS workspace globs).
- No financial data in the chat platform's MongoDB — ever.
- No phone-home to any upstream release/update/marketplace service.
- This module carries its own proprietary license ([LICENSE](LICENSE));
  the repository's root MIT license and its upstream attribution remain
  untouched and continue to govern the chat platform's code.
