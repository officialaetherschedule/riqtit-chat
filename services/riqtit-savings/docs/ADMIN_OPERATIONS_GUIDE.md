# Riqtit Savings — Admin Operations Guide

**Version 1.0 — 31 December 2026**

This guide is the operator manual for the **Riqtit Savings Admin Control
Plane** — the web interface and JSON API through which the platform operator
manages payments, payouts, groups, merchants, KYC, settings and the audit
trail. It matches the admin pages and endpoints defined in the
[Integration Contract](INTEGRATION_CONTRACT.md) §6 exactly. Companion
documents: the [Terms and Conditions](legal/TERMS_AND_CONDITIONS.md), the
[Privacy Policy](legal/PRIVACY_POLICY.md) and the
[API and Ledger Specification](API_AND_LEDGER_SPEC.md).

> **Everything you do is recorded.** Every settings change, payout action,
> freeze, merchant edit and KYC decision writes an immutable entry to the
> `audit_events` table (actor, old value, new value, IP, user agent,
> timestamp). Audit rows can never be edited or deleted (`ERR_AUDIT_IMMUTABLE`).
> Operate accordingly.

---

## 1. Accessing the Admin Control Plane

### 1.1 Logging in

1. The Control Plane has no separate credentials. Click **Sign in** on the
   savings service (or run `/riqtit admin` in chat) and you are redirected to
   the Riqtit chat platform's OAuth2 single sign-on.
2. On callback, the service reads your chat profile and roles. **Any user
   holding the `admin` role on the chat platform automatically inherits
   Riqtit Savings Super Admin privileges** — there is no separate admin
   account to create or sync.
3. If you are an admin, you land on `/admin` (the dashboard). Non-admins are
   redirected to their personal page and cannot reach any `/admin` page or
   `/admin/api/*` endpoint.

### 1.2 Where the Control Plane lives

| Surface | URL / command |
|---|---|
| Standalone web route | `{APP_BASE_URL}/admin` |
| From inside chat | `/riqtit admin` (visible to admins only; replies with the Control Plane link) |
| Admin pages | `/admin` (dashboard) · `/admin/settings` · `/admin/payouts` · `/admin/groups` · `/admin/groups/<id>` · `/admin/merchants` · `/admin/kyc` · `/admin/audit` |
| JSON API | `/admin/api/*` (same session cookie + admin role) |

### 1.3 Admin sub-roles

Chat admins are Super Admins. Additional granular roles are stored in
PostgreSQL (`admin_user_roles`) and can be granted per user:

| Role | Intended scope |
|---|---|
| `SUPER_ADMIN` | Full control, including settings and secrets |
| `FINANCE_OPS` | Payout queue, reconciliation, merchants |
| `COMPLIANCE_KYC_OFFICER` | KYC queue, blacklists, freezes |
| `SUPPORT_MODERATOR` | Groups oversight, member support |

## 2. The Dashboard (`/admin`)

The dashboard shows live financial telemetry, refreshed from the ledger:

`GET /admin/api/telemetry`

| Field | Meaning |
|---|---|
| `escrow_float_pesewas` | Total funds currently held at Paystack (the `ESCROW` account) |
| `locked_deposits_pesewas` | Security deposits currently committed to running groups |
| `available_deposits_pesewas` | Deposits not currently locked |
| `platform_revenue_pesewas` | Fees earned to date (`PLATFORM_REVENUE`) |
| `reserve_pesewas` | Balances of all group reserves (`GROUP_RESERVE`) |
| `payouts_pending` | Count of payouts in the queue awaiting/undergoing processing |
| `payouts_failed` | Count of failed payouts needing attention |

All amounts are integer pesewas (divide by 100 for GHS).

## 3. Plug-and-Play Paystack Activation

The service ships pre-wired for Paystack. **Going live requires zero code
edits and zero restarts** — you paste keys into the Admin Control Plane and
flip a switch. Paystack credentials are stored **AES-256-GCM encrypted** in
the `system_settings` table and are masked (`__SET__`) whenever read back
through the UI or API.

### 3.1 Step-by-step activation

1. **Open settings.** Sign in to the Control Plane and go to `/admin/settings`.
2. **Paste your TEST keys first.** From your Paystack dashboard (test mode),
   copy the **public key** and **secret key** into `paystack_public_key` and
   `paystack_secret_key`. Leave `paystack_mode` on `TEST`.
3. **Set the webhook secret.** Copy the secret from your Paystack dashboard's
   webhook settings into `paystack_webhook_secret`. Paystack posts webhook
   events to `POST {APP_BASE_URL}/webhooks/paystack`.
4. **Test the connection.** Press **Test Paystack Connection**
   (`POST /admin/api/settings/test-paystack`). The service calls Paystack's
   balance endpoint with the currently saved keys and reports
   `{"ok", "mode", "message"}`. Do not proceed until this reports success.
5. **Verify a webhook end-to-end.** While still in TEST mode, make a small
   test contribution (Mobile Money sandbox or a test card) from a test
   account and confirm:
   - the payment shows as a completed transaction with a `charge.success`
     webhook recorded in `webhook_events` with status `PROCESSED`
     (not `INVALID_SIGNATURE` or `DUPLICATE`);
   - the ledger shows the balanced debit/credit pair for the deposit;
   - the member's chat room received the contribution receipt card.
6. **Go LIVE.** In your Paystack dashboard switch to live mode, copy the
   **live** public key and secret key, paste them into
   `paystack_public_key` / `paystack_secret_key`, and flip `paystack_mode`
   to `LIVE`. Press **Test Paystack Connection** again and confirm the
   response reports mode `LIVE`.
7. **Confirm live settlement.** Repeat a real (small) contribution and
   reconcile (`POST /admin/api/reconciliation`) until you are satisfied.

The mode and keys are read live by the payment stack — collections, webhooks
and transfer rails switch over the moment you save. If you need to roll back,
flip `paystack_mode` back to `TEST` and restore the test keys.

### 3.2 Troubleshooting activation

| Symptom | Likely cause / action |
|---|---|
| Test connection returns `ok: false` | Keys wrong for the current mode, or live keys pasted while `paystack_mode` is `TEST` (or vice versa). Re-paste and re-test. |
| Webhooks recorded as `INVALID_SIGNATURE` | `paystack_webhook_secret` does not match the secret configured in the Paystack dashboard. |
| Webhooks recorded as `DUPLICATE` | Paystack retried an event we already processed — this is normal and requires no action (idempotency working as designed). |
| Payments succeed but payouts fail | Live Paystack accounts need transfers enabled and a funded balance; check the payout queue error and Paystack dashboard. |

## 4. Configuring the Bridge Webhook Secret

The savings service and the chat bridge app authenticate every request
between them with **HMAC-SHA256** signatures. A shared secret must be
configured on **both** sides with the same value:

1. Generate a strong random secret (e.g. 32+ bytes of entropy).
2. In the Control Plane, `/admin/settings`, set `bridge_webhook_secret` to
   the value.
3. In the **chat platform administration UI**, open the Riqtit bridge app's
   settings and paste the **same value** into the app setting named
   **"Webhook Secret"**.
4. Save both. Signatures include a timestamp and are rejected if the
   timestamp is more than **300 seconds** from the current time, so also
   confirm both servers' clocks are correct (NTP).

If the secrets mismatch, receipt cards (activation receipts, payment
receipts, payout receipts) stop appearing in group rooms, and bridge calls
fail signature verification — re-check both sides before anything else.

## 5. Live-Configurable Settings Reference

Every operational setting lives in `system_settings` and is editable live at
`/admin/settings` (`GET /admin/api/settings`; `PUT /admin/api/settings/<key>`
with `{"value": …}`). Secrets are write-only through the API (read back as
`__SET__`) and are stored AES-256-GCM encrypted. Every change writes an audit
event recording `admin_id`, `setting_key`, old value (masked if secret), new
value (masked if secret) and timestamp.

| Key | Type | Default | Effect |
|---|---|---|---|
| `paystack_mode` | `TEST` \| `LIVE` | `TEST` at first run | Which Paystack environment collections, webhooks and transfers use. Flip to `LIVE` to go live (§3). |
| `paystack_public_key` | secret | — | Paystack public key for the current mode. |
| `paystack_secret_key` | secret | — | Paystack secret key for the current mode. |
| `paystack_webhook_secret` | secret | — | Secret used to verify `x-paystack-signature` (HMAC-SHA512) on incoming webhooks. |
| `bridge_webhook_secret` | secret | — | Shared HMAC-SHA256 secret with the chat bridge app (§4). |
| `auto_payout_enabled` | bool | toggle | Global auto-payout switch. `false` pauses all automatic payouts (also written by the pause/resume buttons, §6). |
| `payout_schedule_mode` | `INSTANT_ON_POT_FULL` \| `SCHEDULED_TIME_GMT` \| `MANUAL_ADMIN_APPROVAL_ABOVE_THRESHOLD` | — | How payouts are released: instantly when the cycle pot is full (express fee may apply); at the configured schedule time; or held for admin sign-off above the threshold. |
| `manual_approval_threshold_pesewas` | int | `5000000` (GHS 50,000.00) | In manual-approval mode, single payouts above this amount are held for approve/hold sign-off. |
| `settlement_cutoff_utc` | string `HH:MM` | `23:59` | Daily UTC cut-off at which the settlement worker settles payout cycles. |
| `grace_period_hours` | int | `24` | Hours after a cycle closes before misses are enforced and the cycle settles. |
| `platform_payout_fee_bps` | int | `200` (2.00%) | Fee deducted from each payout, credited to `PLATFORM_REVENUE`. |
| `group_reserve_buffer_bps` | int | `100` (1.00%) | Per-cycle buffer withheld from each contribution into `GROUP_RESERVE`; refunded equally at group completion. |
| `late_admin_fee_pesewas` | int | `1000` (GHS 10.00) | Fee debited from a member's deposit when a missed payment is covered. |
| `pre_payout_early_exit_penalty_bps` | int | `1000` (10.00%) | Penalty on (contributions paid + remaining deposit) applied when a member is removed for a pre-payout default; penalty goes to the group reserve. |
| `instant_payout_express_fee_pesewas` | int | `1000` (GHS 10.00) | Optional express fee applied to instant disbursements (instant payout mode). |
| `slot_deposit_multipliers` | json | `{"early": 2.5, "middle": 1.5, "late": 1.0}` | Multipliers of one contribution for early/middle/late slots when computing security deposits. |
| `public_groups_enabled` | bool | toggle | Feature flag: public rotating groups. |
| `private_groups_enabled` | bool | toggle | Feature flag: private rotating groups. |
| `individual_savings_enabled` | bool | toggle | Feature flag: individual goal savings. |

Where the default column shows "—" or "toggle", no value is pinned by the
schema seed; the **current live value is always shown on `/admin/settings`**.
Basis-point values: 1 bp = 0.01%. Pesewas: 1 GHS = 100 pesewas.

> Changing fees or deposit multipliers affects **new** group activity; the
> rules of a group that is already `ACTIVE` are locked and never change
> retroactively (`ERR_ACTIVE_GROUP_RULES_LOCKED`).

## 6. Payout Queue Management (`/admin/payouts`)

The payout queue (`payout_queue` table) tracks every disbursement to a member
or merchant. Open `/admin/payouts` or call `GET /admin/api/payouts?status=`
with one of `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`, `ON_HOLD`,
`CANCELLED`.

| Action | Endpoint | Behaviour |
|---|---|---|
| **Retry a failed payout** | `POST /admin/api/payouts/<id>/retry` | Re-attempts the Paystack transfer. **Retry is idempotent**: the payout's `idempotency_key` guarantees a retried transfer can never double-pay, even if the first attempt actually succeeded at Paystack. Safe to press repeatedly. |
| **Approve a held payout** | `POST /admin/api/payouts/<id>/approve` | Releases a payout that was held for high-value sign-off (see below). |
| **Hold a payout** | `POST /admin/api/payouts/<id>/hold` | Manually holds a payout from being disbursed. |
| **Pause all auto-payouts** | `POST /admin/api/payouts/pause` | Writes `auto_payout_enabled = false` (plus an audit event). Use during incidents; queues accumulate in `PENDING`. |
| **Resume auto-payouts** | `POST /admin/api/payouts/resume` | Writes `auto_payout_enabled = true` (plus an audit event). Queued payouts resume. |

**High-value payouts.** When `payout_schedule_mode` is
`MANUAL_ADMIN_APPROVAL_ABOVE_THRESHOLD`, any single payout above
`manual_approval_threshold_pesewas` (default GHS 50,000.00) is created with
`needs_approval` and waits in `ON_HOLD` for a Finance sign-off via
approve/hold. Check `payouts_failed` on the dashboard daily: every FAILED row
carries a `last_error` and `retry_count`, and members will be waiting on it.

## 7. Groups Oversight (`/admin/groups`, `/admin/groups/<id>`)

`GET /admin/api/groups` lists all groups (public and private) with their
state; `GET /admin/api/groups/<id>` returns full oversight detail for one
group, including its `rule_hash`, per-member contribution and miss counters,
and the slot-takeover waitlist.

### 7.1 Verifying the rule lock (`rule_hash`)

1. Open the group's chat room and find the pinned **GROUP_ACTIVATED receipt
   card**, which shows the group's rules and their `rule_hash` (SHA-256 of the
   canonical rules JSON).
2. On `/admin/groups/<id>`, compare the card's hash with the group's stored
   `rule_hash` and rules. They must match character-for-character.
3. Remember the rule lock is enforced by the database: contribution amount,
   cadence, deposit policy, target members, payout schedule and visibility of
   an `ACTIVE` group **cannot be changed by anyone, including you**
   (`ERR_ACTIVE_GROUP_RULES_LOCKED`), and a group in `FUNDING_LOCK` or
   `ACTIVE` cannot be deleted (`ERR_ACTIVE_GROUP_DELETE_FORBIDDEN`).

### 7.2 Missed-payment alerts

The settlement worker posts chat-room alert receipts when it covers a missed
payment. On the group page, review per-member `missed_post_payout_count` and
`missed_pre_payout_count` and member states
(`ACTIVE`, `WARNING_DELINQUENT`, `OPTED_OUT_DEFAULT`, `OPTED_OUT_PRE_PAYOUT`,
`REPLACED`). The automated consequences (deposit debits, the GHS 10 late fee,
trust-score deductions, sweeps, freezes and blacklisting) are applied by the
worker — your role is to review alerts, respond to appeals, and watch for
abuse patterns.

### 7.3 Slot-takeover waitlists

When a default frees a slot, the slot is offered to the group's takeover
waitlist (`slot_takeover_waitlist`, ordered by `position`). Inspect the
waitlist on the group page: the next eligible member takes over the slot and
its deposit obligations. Use the list when members ask where they stand.

### 7.4 Freezing and unfreezing wallets

| Action | Endpoint |
|---|---|
| Freeze a wallet | `POST /admin/api/users/<id>/freeze` |
| Unfreeze a wallet | `POST /admin/api/users/<id>/unfreeze` |

Freezing is used for suspected fraud or abuse. A frozen user receives
`ERR_WALLET_FROZEN` on all financial actions until unfrozen; their funds
remain fully recorded in the ledger. Freezes and unfreezes are audit-logged
with your admin id — always record the reason in your case notes, since
users have a right of appeal (see the Terms, §15).

## 8. Partner Merchants (`/admin/merchants`)

`GET /admin/api/merchants`, `POST /admin/api/merchants`,
`PUT /admin/api/merchants/<id>` manage the directory of approved partner
merchants with whom users can redeem savings at zero user fee.

| Field | Notes |
|---|---|
| `name` | Merchant display name |
| `paystack_subaccount_code` | The merchant's Paystack **subaccount code** — required for split-payment disbursements. Unique per merchant. |
| `affiliate_split_bps` | The merchant's affiliate share, **300–700 bps (3%–7%)**. The database rejects values outside this range. |
| `active` | Enable/disable the merchant without deleting it |

When a user redeems with a merchant, the redemption is disbursed as a Paystack
split to the merchant's subaccount, and the merchant's affiliate share is
tracked in the `MERCHANT:<merchant_id>` ledger account until disbursed. Users
pay no platform fee on redemptions.

## 9. KYC Queue (`/admin/kyc`)

`GET /admin/api/kyc` lists pending verifications; `POST /admin/api/kyc/<id>/approve`
and `POST /admin/api/kyc/<id>/reject` decide them.

- Each verification stores the applicant's **Ghana Card as a salted SHA-256
  hash only** — the raw number is never stored, and you will never see it in
  the queue. Approve/reject based on the submitted evidence, not the hash.
- Decisions are recorded with `reviewed_by` (your admin id) and `reviewed_at`,
  and are audit-logged. A user has at most one verification record
  (`UNIQUE (user_id)`); statuses are `PENDING`, `APPROVED`, `REJECTED`.
- The same hash space is used by the default-tracking blacklist
  (`public_group_blacklist`), which the settlement worker writes
  automatically after a post-payout default. Review blacklist entries when
  handling appeals; lifting a wallet freeze does not by itself remove a
  blacklist entry — handle both explicitly.

## 10. Audit Explorer (`/admin/audit`)

`GET /admin/api/audit?action=&actor_id=&from=&to=&export=json|csv` filters and
exports the immutable `audit_events` log — every penny moved and every
admin/user action taken on the platform.

- **Filters**: `action` (e.g. a settings change or payout action), `actor_id`
  (user or admin), `from`/`to` timestamps.
- **Each row records**: actor id and actor type
  (`USER`, `ADMIN`, `SYSTEM`, `BRIDGE`, `PAYSTACK`), action, entity type/id,
  IP address, user agent, `before_state` and `after_state`, and `created_at`.
- **Export**: `export=json` or `export=csv` downloads the filtered result set
  for regulator requests, forensic review or archiving.
- Rows are append-only: the database rejects updates and deletes
  (`ERR_AUDIT_IMMUTABLE`). Corrections are made by new events, never edits.

## 11. Reconciliation

`POST /admin/api/reconciliation` compares the **live Paystack balance**
against the **`ESCROW` ledger balance** (the ledger's mirror of funds held at
Paystack) and reports the two figures with their difference.

- **Match** → normal state. Run it daily and before closing the books.
- **Mismatch** → investigate immediately, in this order:
  1. **In-flight payouts** — transfers initiated but not yet completed at
     Paystack appear as a temporary difference; re-run after settlement.
  2. **Webhook gaps** — check `/admin/audit` and `webhook_events` for
     `charge.success` events in `RECEIVED`/`ERROR` (a collection that Paystack
     accepted but we did not yet process will not be in the ledger).
  3. **Mode mismatch** — confirm `paystack_mode`: the reconciliation calls
     whichever Paystack environment is currently configured.
  4. **Manual transfers** — any movement made directly in the Paystack
     dashboard bypasses the ledger; avoid manual transfers in the Paystack
     dashboard entirely.

## 12. Quick Reference — Daily Operator Checklist

1. Open `/admin` — check `payouts_failed` and `payouts_pending`.
2. Clear FAILED payouts: read `last_error`, fix the cause, use **retry**
   (idempotent — safe).
3. Approve or hold any `ON_HOLD` high-value payouts.
4. Run **reconciliation**; investigate any difference (§11).
5. Review group alerts and waitlists; handle appeals (freeze/unfreeze).
6. Clear the KYC queue.
7. Spot-check the audit explorer for unexpected admin actions.
