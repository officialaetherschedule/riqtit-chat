"""SQLAlchemy Core tables mirroring db/schema.sql (DDL authority stays in schema.sql)."""
from sqlalchemy import (
    TIMESTAMP,
    Table,
    Column,
    Integer,
    BigInteger,
    Boolean,
    Date,
    String,
    Text,
    JSON,
    MetaData,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB

metadata = MetaData()

users = Table(
    "users", metadata,
    Column("id", UUID, primary_key=True),
    Column("chat_user_id", Text, nullable=False, unique=True),
    Column("chat_username", Text),
    Column("full_name", Text, nullable=False),
    Column("email", Text),
    Column("google_sub", Text),
    Column("date_of_birth", Date),
    Column("gender", Text),
    Column("country_code", String(2)),
    Column("phone_e164", Text),
    Column("city_region", Text),
    Column("profile_completed", Boolean, nullable=False, default=False),
    Column("wallet_frozen", Boolean, nullable=False, default=False),
    Column("trust_score", Integer, nullable=False, default=100),
    Column("ghana_card_hash", Text),
    Column("created_at", TIMESTAMP, nullable=False),
    Column("updated_at", TIMESTAMP, nullable=False),
)

system_settings = Table(
    "system_settings", metadata,
    Column("key", Text, primary_key=True),
    Column("value_type", Text, nullable=False),
    Column("value_text", Text),
    Column("value_int", BigInteger),
    Column("value_json", JSONB),
    Column("value_encrypted", Text),
    Column("is_secret", Boolean, nullable=False, default=False),
    Column("description", Text),
    Column("updated_by", UUID, ForeignKey("users.id")),
    Column("updated_at", TIMESTAMP, nullable=False),
)

admin_user_roles = Table(
    "admin_user_roles", metadata,
    Column("user_id", UUID, ForeignKey("users.id"), primary_key=True),
    Column("role", Text, primary_key=True),
    Column("granted_by", UUID, ForeignKey("users.id")),
    Column("granted_at", TIMESTAMP, nullable=False),
)

partner_merchants = Table(
    "partner_merchants", metadata,
    Column("id", UUID, primary_key=True),
    Column("name", Text, nullable=False),
    Column("paystack_subaccount_code", Text, nullable=False, unique=True),
    Column("affiliate_split_bps", Integer, nullable=False),
    Column("active", Boolean, nullable=False, default=True),
    Column("created_at", TIMESTAMP, nullable=False),
    Column("updated_at", TIMESTAMP, nullable=False),
)

savings_groups = Table(
    "savings_groups", metadata,
    Column("id", UUID, primary_key=True),
    Column("name", Text, nullable=False),
    Column("description", Text),
    Column("visibility", Text, nullable=False),
    Column("state", Text, nullable=False),
    Column("contribution_amount_pesewas", BigInteger, nullable=False),
    Column("cadence_days", Integer, nullable=False),
    Column("deposit_policy", Text, nullable=False),
    Column("target_members", Integer, nullable=False),
    Column("payout_schedule", Text, nullable=False),
    Column("rule_hash", Text),
    Column("settled_payout_cycles", Integer, nullable=False, default=0),
    Column("current_cycle", Integer, nullable=False, default=0),
    Column("cycle_started_at", TIMESTAMP),
    Column("room_id", Text),
    Column("created_by", UUID, ForeignKey("users.id"), nullable=False),
    Column("created_at", TIMESTAMP, nullable=False),
    Column("updated_at", TIMESTAMP, nullable=False),
)

group_memberships = Table(
    "group_memberships", metadata,
    Column("id", UUID, primary_key=True),
    Column("group_id", UUID, ForeignKey("savings_groups.id"), nullable=False),
    Column("user_id", UUID, ForeignKey("users.id"), nullable=False),
    Column("slot_number", Integer, nullable=False),
    Column("security_deposit_pesewas", BigInteger, nullable=False, default=0),
    Column("paid_contribution_count", Integer, nullable=False, default=0),
    Column("missed_post_payout_count", Integer, nullable=False, default=0),
    Column("missed_pre_payout_count", Integer, nullable=False, default=0),
    Column("member_state", Text, nullable=False, default="ACTIVE"),
    Column("joined_at", TIMESTAMP, nullable=False),
    Column("left_at", TIMESTAMP),
    UniqueConstraint("group_id", "slot_number", name="uq_membership_slot"),
    UniqueConstraint("group_id", "user_id", name="uq_membership_user"),
)

cycle_contributions = Table(
    "cycle_contributions", metadata,
    Column("group_id", UUID, ForeignKey("savings_groups.id"), primary_key=True),
    Column("cycle", Integer, primary_key=True),
    Column("user_id", UUID, ForeignKey("users.id"), primary_key=True),
    Column("amount_pesewas", BigInteger, nullable=False),
    Column("source", Text, nullable=False, default="PAYSTACK"),
    Column("paid_at", TIMESTAMP, nullable=False),
)

slot_takeover_waitlist = Table(
    "slot_takeover_waitlist", metadata,
    Column("id", UUID, primary_key=True),
    Column("group_id", UUID, ForeignKey("savings_groups.id"), nullable=False),
    Column("user_id", UUID, ForeignKey("users.id"), nullable=False),
    Column("position", Integer, nullable=False),
    Column("created_at", TIMESTAMP, nullable=False),
    UniqueConstraint("group_id", "user_id", name="uq_waitlist_user"),
)

public_group_blacklist = Table(
    "public_group_blacklist", metadata,
    Column("id", UUID, primary_key=True),
    Column("user_id", UUID, ForeignKey("users.id"), nullable=False),
    Column("ghana_card_hash", Text, nullable=False, unique=True),
    Column("reason", Text),
    Column("created_at", TIMESTAMP, nullable=False),
)

savings_goals = Table(
    "savings_goals", metadata,
    Column("id", UUID, primary_key=True),
    Column("user_id", UUID, ForeignKey("users.id"), nullable=False),
    Column("name", Text, nullable=False),
    Column("target_pesewas", BigInteger, nullable=False),
    Column("state", Text, nullable=False),
    Column("target_date", Date),
    Column("completed_at", TIMESTAMP),
    Column("created_at", TIMESTAMP, nullable=False),
)

kyc_verifications = Table(
    "kyc_verifications", metadata,
    Column("id", UUID, primary_key=True),
    Column("user_id", UUID, ForeignKey("users.id"), nullable=False, unique=True),
    Column("ghana_card_hash", Text, nullable=False),
    Column("status", Text, nullable=False, default="PENDING"),
    Column("reviewed_by", UUID, ForeignKey("users.id")),
    Column("reviewed_at", TIMESTAMP),
    Column("created_at", TIMESTAMP, nullable=False),
)

transactions = Table(
    "transactions", metadata,
    Column("id", UUID, primary_key=True),
    Column("kind", Text, nullable=False),
    Column("status", Text, nullable=False, default="COMPLETED"),
    Column("idempotency_key", Text, unique=True),
    Column("external_ref", Text),
    Column("meta", JSONB),
    Column("created_by", UUID, ForeignKey("users.id")),
    Column("created_at", TIMESTAMP, nullable=False),
)

ledger_entries = Table(
    "ledger_entries", metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("transaction_group_id", UUID, ForeignKey("transactions.id"), nullable=False),
    Column("account_code", Text, nullable=False),
    Column("direction", Text, nullable=False),
    Column("amount_pesewas", BigInteger, nullable=False),
    Column("ref_type", Text),
    Column("ref_id", UUID),
    Column("memo", Text),
    Column("created_by", UUID, ForeignKey("users.id")),
    Column("created_at", TIMESTAMP, nullable=False),
)

audit_events = Table(
    "audit_events", metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("actor_id", UUID),
    Column("actor_type", Text, nullable=False, default="USER"),
    Column("action", Text, nullable=False),
    Column("entity_type", Text),
    Column("entity_id", Text),
    Column("ip_address", Text),
    Column("user_agent", Text),
    Column("before_state", JSONB),
    Column("after_state", JSONB),
    Column("created_at", TIMESTAMP, nullable=False),
)

webhook_events = Table(
    "webhook_events", metadata,
    Column("id", Text, primary_key=True),
    Column("source", Text, nullable=False),
    Column("event_type", Text),
    Column("payload", JSONB, nullable=False),
    Column("signature", Text),
    Column("status", Text, nullable=False),
    Column("error", Text),
    Column("received_at", TIMESTAMP, nullable=False),
    Column("processed_at", TIMESTAMP),
)

payout_queue = Table(
    "payout_queue", metadata,
    Column("id", UUID, primary_key=True),
    Column("group_id", UUID, ForeignKey("savings_groups.id")),
    Column("goal_id", UUID, ForeignKey("savings_goals.id")),
    Column("cycle", Integer),
    Column("recipient_user_id", UUID, ForeignKey("users.id"), nullable=False),
    Column("merchant_id", UUID, ForeignKey("partner_merchants.id")),
    Column("recipient_code", Text),
    Column("amount_pesewas", BigInteger, nullable=False),
    Column("fee_pesewas", BigInteger, nullable=False, default=0),
    Column("status", Text, nullable=False, default="PENDING"),
    Column("idempotency_key", Text, unique=True),
    Column("paystack_transfer_code", Text),
    Column("paystack_otp_url", Text),
    Column("needs_approval", Boolean, nullable=False, default=False),
    Column("approved_by", UUID, ForeignKey("users.id")),
    Column("retry_count", Integer, nullable=False, default=0),
    Column("last_error", Text),
    Column("created_at", TIMESTAMP, nullable=False),
    Column("updated_at", TIMESTAMP, nullable=False),
)
