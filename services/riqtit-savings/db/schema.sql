-- =====================================================================
-- Riqtit Savings Engine — PostgreSQL schema (v1)
-- ---------------------------------------------------------------------
-- Conventions:
--  * All money is BIGINT minor units (pesewas: 1 GHS = 100 pesewas).
--    Never FLOAT/DOUBLE.
--  * Balances are DERIVED from ledger_entries (SUM(credit) - SUM(debit)).
--    No mutable balance columns anywhere.
--  * ledger_entries and audit_events are append-only (triggers + REVOKE).
--  * Active group rules are locked at DB level (trigger).
-- =====================================================================

CREATE TABLE IF NOT EXISTS schema_migrations (
    version    TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------- users
CREATE TABLE IF NOT EXISTS users (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chat_user_id      TEXT NOT NULL UNIQUE,
    chat_username     TEXT,
    full_name         TEXT NOT NULL,
    email             TEXT,
    google_sub        TEXT,
    date_of_birth     DATE,
    gender            TEXT CHECK (gender IN ('MALE', 'FEMALE', 'PREFER_NOT_TO_SAY')),
    country_code      CHAR(2),
    phone_e164        TEXT,
    city_region       TEXT,
    profile_completed BOOLEAN NOT NULL DEFAULT FALSE,
    wallet_frozen     BOOLEAN NOT NULL DEFAULT FALSE,
    trust_score       INT NOT NULL DEFAULT 100 CHECK (trust_score BETWEEN 0 AND 100),
    ghana_card_hash   TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- STRICT 18+ AGE GATE (spec §4.1): a birth date, when present, must be
    -- at least 18 years in the past. Under-age dates can never be stored.
    CONSTRAINT users_adult_only CHECK (
        date_of_birth IS NULL OR date_of_birth <= CURRENT_DATE - INTERVAL '18 years'
    ),
    -- a profile can only be marked complete once the mandatory fields exist
    CONSTRAINT users_profile_complete_requires_fields CHECK (
        NOT profile_completed OR (
            date_of_birth IS NOT NULL AND gender IS NOT NULL
            AND country_code IS NOT NULL AND phone_e164 IS NOT NULL
        )
    )
);
CREATE INDEX IF NOT EXISTS idx_users_chat_user_id ON users (chat_user_id);
CREATE INDEX IF NOT EXISTS idx_users_ghana_card_hash ON users (ghana_card_hash) WHERE ghana_card_hash IS NOT NULL;

-- ------------------------------------------------------- system_settings
-- Everything operational lives here (spec §2.2) — the .env stays minimal.
-- Secrets are stored AES-256-GCM encrypted in value_encrypted.
CREATE TABLE IF NOT EXISTS system_settings (
    key             TEXT PRIMARY KEY,
    value_type      TEXT NOT NULL CHECK (value_type IN ('string', 'int', 'bool', 'json', 'secret')),
    value_text      TEXT,
    value_int       BIGINT,
    value_json      JSONB,
    value_encrypted TEXT,
    is_secret       BOOLEAN NOT NULL DEFAULT FALSE,
    description     TEXT,
    updated_by      UUID REFERENCES users (id),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- --------------------------------------------------------- admin roles
CREATE TABLE IF NOT EXISTS admin_user_roles (
    user_id    UUID NOT NULL REFERENCES users (id),
    role       TEXT NOT NULL CHECK (role IN ('SUPER_ADMIN', 'FINANCE_OPS', 'COMPLIANCE_KYC_OFFICER', 'SUPPORT_MODERATOR')),
    granted_by UUID REFERENCES users (id),
    granted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, role)
);

-- ---------------------------------------------------------- merchants
CREATE TABLE IF NOT EXISTS partner_merchants (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                    TEXT NOT NULL,
    paystack_subaccount_code TEXT NOT NULL UNIQUE,
    affiliate_split_bps     INT NOT NULL CHECK (affiliate_split_bps BETWEEN 300 AND 700),
    active                  BOOLEAN NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------- rotating savings groups
CREATE TABLE IF NOT EXISTS savings_groups (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                        TEXT NOT NULL,
    description                 TEXT,
    visibility                  TEXT NOT NULL CHECK (visibility IN ('PRIVATE', 'PUBLIC')),
    state                       TEXT NOT NULL DEFAULT 'DRAFT'
                                CHECK (state IN ('DRAFT', 'FUNDING_LOCK', 'ACTIVE', 'COMPLETED', 'CANCELLED')),
    contribution_amount_pesewas BIGINT NOT NULL CHECK (contribution_amount_pesewas > 0),
    cadence_days                INT NOT NULL CHECK (cadence_days >= 1),
    deposit_policy              TEXT NOT NULL DEFAULT 'DYNAMIC_SCALED'
                                CHECK (deposit_policy IN ('DYNAMIC_SCALED', 'FLAT_1X')),
    target_members              INT NOT NULL CHECK (target_members BETWEEN 2 AND 100),
    payout_schedule             TEXT NOT NULL DEFAULT 'ROTATIONAL'
                                CHECK (payout_schedule IN ('ROTATIONAL')),
    rule_hash                   TEXT,
    settled_payout_cycles       INT NOT NULL DEFAULT 0,
    current_cycle               INT NOT NULL DEFAULT 0,
    cycle_started_at            TIMESTAMPTZ,
    room_id                     TEXT,
    created_by                  UUID NOT NULL REFERENCES users (id),
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS group_memberships (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    group_id                 UUID NOT NULL REFERENCES savings_groups (id),
    user_id                  UUID NOT NULL REFERENCES users (id),
    slot_number              INT NOT NULL,
    security_deposit_pesewas BIGINT NOT NULL DEFAULT 0,
    paid_contribution_count  INT NOT NULL DEFAULT 0,
    missed_post_payout_count INT NOT NULL DEFAULT 0,
    missed_pre_payout_count  INT NOT NULL DEFAULT 0,
    member_state             TEXT NOT NULL DEFAULT 'ACTIVE'
                             CHECK (member_state IN ('ACTIVE', 'WARNING_DELINQUENT', 'OPTED_OUT_DEFAULT',
                                                     'OPTED_OUT_PRE_PAYOUT', 'REPLACED')),
    joined_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    left_at                  TIMESTAMPTZ,
    UNIQUE (group_id, slot_number),
    UNIQUE (group_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_memberships_user ON group_memberships (user_id);

CREATE TABLE IF NOT EXISTS cycle_contributions (
    group_id         UUID NOT NULL REFERENCES savings_groups (id),
    cycle            INT NOT NULL,
    user_id          UUID NOT NULL REFERENCES users (id),
    amount_pesewas   BIGINT NOT NULL CHECK (amount_pesewas > 0),
    source           TEXT NOT NULL DEFAULT 'PAYSTACK',
    paid_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (group_id, cycle, user_id)
);

CREATE TABLE IF NOT EXISTS slot_takeover_waitlist (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    group_id   UUID NOT NULL REFERENCES savings_groups (id),
    user_id    UUID NOT NULL REFERENCES users (id),
    position   INT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (group_id, user_id)
);

-- Ghana Card hashes blacklisted from PUBLIC groups after a default (spec §6.2)
CREATE TABLE IF NOT EXISTS public_group_blacklist (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users (id),
    ghana_card_hash TEXT NOT NULL,
    reason          TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (ghana_card_hash)
);

-- ------------------------------------------------- individual target savings
CREATE TABLE IF NOT EXISTS savings_goals (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id        UUID NOT NULL REFERENCES users (id),
    name           TEXT NOT NULL,
    target_pesewas BIGINT NOT NULL CHECK (target_pesewas > 0),
    state          TEXT NOT NULL DEFAULT 'ACTIVE'
                   CHECK (state IN ('ACTIVE', 'COMPLETED', 'WITHDRAWN', 'CANCELLED')),
    target_date    DATE,
    completed_at   TIMESTAMPTZ,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_goals_user ON savings_goals (user_id);

-- -------------------------------------------------------------- KYC queue
CREATE TABLE IF NOT EXISTS kyc_verifications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users (id),
    ghana_card_hash TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'PENDING'
                    CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    reviewed_by     UUID REFERENCES users (id),
    reviewed_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id)
);

-- ------------------------------------------------- transactions (ledger header)
CREATE TABLE IF NOT EXISTS transactions (
    id              UUID PRIMARY KEY,
    kind            TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'COMPLETED' CHECK (status IN ('COMPLETED', 'FAILED', 'REVERSED')),
    idempotency_key TEXT UNIQUE,
    external_ref    TEXT,
    meta            JSONB,
    created_by      UUID REFERENCES users (id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------- ledger (append-only)
CREATE TABLE IF NOT EXISTS ledger_entries (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_group_id UUID NOT NULL REFERENCES transactions (id),
    account_code        TEXT NOT NULL,
    direction           TEXT NOT NULL CHECK (direction IN ('DEBIT', 'CREDIT')),
    amount_pesewas      BIGINT NOT NULL CHECK (amount_pesewas > 0),
    ref_type            TEXT,
    ref_id              UUID,
    memo                TEXT,
    created_by          UUID REFERENCES users (id),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_ledger_group ON ledger_entries (transaction_group_id);
CREATE INDEX IF NOT EXISTS idx_ledger_account ON ledger_entries (account_code);

-- Database-level immutability (spec §5.4)
REVOKE UPDATE, DELETE ON ledger_entries FROM PUBLIC;

CREATE OR REPLACE FUNCTION riqtit_ledger_immutable() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'ERR_LEDGER_IMMUTABLE';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_ledger_immutable ON ledger_entries;
CREATE TRIGGER trg_ledger_immutable
    BEFORE UPDATE OR DELETE ON ledger_entries
    FOR EACH ROW EXECUTE FUNCTION riqtit_ledger_immutable();

-- Deferred constraint: every transaction group must balance at commit
-- (spec §5.3: SUM(DEBIT) == SUM(CREDIT) per transaction_group_id).
CREATE OR REPLACE FUNCTION riqtit_ledger_group_balanced() RETURNS trigger AS $$
DECLARE
    total_debit  BIGINT;
    total_credit BIGINT;
BEGIN
    SELECT COALESCE(SUM(amount_pesewas) FILTER (WHERE direction = 'DEBIT'), 0),
           COALESCE(SUM(amount_pesewas) FILTER (WHERE direction = 'CREDIT'), 0)
    INTO total_debit, total_credit
    FROM ledger_entries
    WHERE transaction_group_id = NEW.transaction_group_id;

    IF total_debit <> total_credit THEN
        RAISE EXCEPTION 'ERR_UNBALANCED_LEDGER_GROUP: group % debits % credits %',
            NEW.transaction_group_id, total_debit, total_credit;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_ledger_group_balanced ON ledger_entries;
CREATE CONSTRAINT TRIGGER trg_ledger_group_balanced
    AFTER INSERT ON ledger_entries
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION riqtit_ledger_group_balanced();

-- ---------------------------------------------------- audit (append-only)
CREATE TABLE IF NOT EXISTS audit_events (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id    UUID,
    actor_type  TEXT NOT NULL DEFAULT 'USER'
                CHECK (actor_type IN ('USER', 'ADMIN', 'SYSTEM', 'BRIDGE', 'PAYSTACK')),
    action      TEXT NOT NULL,
    entity_type TEXT,
    entity_id   TEXT,
    ip_address  TEXT,
    user_agent  TEXT,
    before_state JSONB,
    after_state  JSONB,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_events (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_events (action);
CREATE INDEX IF NOT EXISTS idx_audit_actor ON audit_events (actor_id);

REVOKE UPDATE, DELETE ON audit_events FROM PUBLIC;

CREATE OR REPLACE FUNCTION riqtit_audit_immutable() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'ERR_AUDIT_IMMUTABLE';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_immutable ON audit_events;
CREATE TRIGGER trg_audit_immutable
    BEFORE UPDATE OR DELETE ON audit_events
    FOR EACH ROW EXECUTE FUNCTION riqtit_audit_immutable();

-- --------------------------------------------------------------- webhooks
CREATE TABLE IF NOT EXISTS webhook_events (
    id           TEXT PRIMARY KEY,          -- provider event id (idempotency)
    source       TEXT NOT NULL DEFAULT 'PAYSTACK',
    event_type   TEXT,
    payload      JSONB NOT NULL,
    signature    TEXT,
    status       TEXT NOT NULL DEFAULT 'RECEIVED'
                 CHECK (status IN ('RECEIVED', 'PROCESSED', 'DUPLICATE', 'INVALID_SIGNATURE', 'ERROR')),
    error        TEXT,
    received_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at TIMESTAMPTZ
);

-- ----------------------------------------------------------- payout queue
CREATE TABLE IF NOT EXISTS payout_queue (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    group_id              UUID REFERENCES savings_groups (id),
    goal_id               UUID REFERENCES savings_goals (id),
    cycle                 INT,
    recipient_user_id     UUID NOT NULL REFERENCES users (id),
    merchant_id           UUID REFERENCES partner_merchants (id),
    recipient_code        TEXT,             -- paystack transfer recipient code
    amount_pesewas        BIGINT NOT NULL CHECK (amount_pesewas > 0),
    fee_pesewas           BIGINT NOT NULL DEFAULT 0,
    status                TEXT NOT NULL DEFAULT 'PENDING'
                          CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED', 'ON_HOLD', 'CANCELLED')),
    idempotency_key       TEXT UNIQUE,
    paystack_transfer_code TEXT,
    paystack_otp_url      TEXT,
    needs_approval        BOOLEAN NOT NULL DEFAULT FALSE,
    approved_by           UUID REFERENCES users (id),
    retry_count           INT NOT NULL DEFAULT 0,
    last_error            TEXT,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_payout_status ON payout_queue (status);

-- ======================================================== GROUP GUARDS

-- Rule Lock (spec §6.1): once ACTIVE, the rules can never change.
CREATE OR REPLACE FUNCTION riqtit_active_group_rules_locked() RETURNS trigger AS $$
BEGIN
    IF OLD.state = 'ACTIVE' AND (
           NEW.contribution_amount_pesewas IS DISTINCT FROM OLD.contribution_amount_pesewas
        OR NEW.cadence_days                IS DISTINCT FROM OLD.cadence_days
        OR NEW.deposit_policy              IS DISTINCT FROM OLD.deposit_policy
        OR NEW.target_members              IS DISTINCT FROM OLD.target_members
        OR NEW.payout_schedule             IS DISTINCT FROM OLD.payout_schedule
        OR NEW.visibility                  IS DISTINCT FROM OLD.visibility
    ) THEN
        RAISE EXCEPTION 'ERR_ACTIVE_GROUP_RULES_LOCKED';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_active_group_rules_locked ON savings_groups;
CREATE TRIGGER trg_active_group_rules_locked
    BEFORE UPDATE ON savings_groups
    FOR EACH ROW EXECUTE FUNCTION riqtit_active_group_rules_locked();

-- Deletion Lock (spec §6.1): an active rotating group can never be deleted.
CREATE OR REPLACE FUNCTION riqtit_active_group_delete_forbidden() RETURNS trigger AS $$
BEGIN
    IF OLD.state IN ('FUNDING_LOCK', 'ACTIVE') THEN
        RAISE EXCEPTION 'ERR_ACTIVE_GROUP_DELETE_FORBIDDEN';
    END IF;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_active_group_delete_forbidden ON savings_groups;
CREATE TRIGGER trg_active_group_delete_forbidden
    BEFORE DELETE ON savings_groups
    FOR EACH ROW EXECUTE FUNCTION riqtit_active_group_delete_forbidden();

-- updated_at maintenance
CREATE OR REPLACE FUNCTION riqtit_touch_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_touch_users ON users;
CREATE TRIGGER trg_touch_users BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION riqtit_touch_updated_at();
DROP TRIGGER IF EXISTS trg_touch_groups ON savings_groups;
CREATE TRIGGER trg_touch_groups BEFORE UPDATE ON savings_groups
    FOR EACH ROW EXECUTE FUNCTION riqtit_touch_updated_at();
DROP TRIGGER IF EXISTS trg_touch_payouts ON payout_queue;
CREATE TRIGGER trg_touch_payouts BEFORE UPDATE ON payout_queue
    FOR EACH ROW EXECUTE FUNCTION riqtit_touch_updated_at();
