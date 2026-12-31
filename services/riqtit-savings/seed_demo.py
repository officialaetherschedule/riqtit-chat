"""Seeds realistic demo data for the screenshot walkthrough.

Uses the app's own ledger and engine functions so every penny balances and
the audit trail is real. Run against the dev database only.
"""
import base64
import os
import uuid

os.environ["DATABASE_URL"] = "postgresql+psycopg2://riqtit:riqtit@localhost:5433/riqtit_savings"
os.environ["MASTER_ENCRYPTION_KEY"] = os.environ.get(
    "SEED_KEY", base64.b64encode(b"demo-key-0123456789abcdef01234").decode()[:44]
)
os.environ["APP_BASE_URL"] = "http://localhost:8000"
os.environ["CHAT_INTERNAL_URL"] = "http://localhost:3000"

from sqlalchemy import text  # noqa: E402

from app import ledger  # noqa: E402
from app.db import get_engine  # noqa: E402
from app.migrate import run_migrations  # noqa: E402
from app.settings_service import set_setting  # noqa: E402
from app.settlement import engine  # noqa: E402

# fresh schema
with get_engine().begin() as conn:
    conn.exec_driver_sql("DROP SCHEMA public CASCADE")
    conn.exec_driver_sql("CREATE SCHEMA public")
run_migrations()

# ------------------------------------------------------------- settings
set_setting("paystack_public_key", "pk_test_x1y2z3demo4f5g6h7j8k9")
set_setting("paystack_secret_key", "sk_test_" + "demo1a2b3c4d5e6f7g8h9i0j")  # dummy demo value
set_setting("paystack_webhook_secret", "whsec_" + "demo_9z8y7x6w5v")  # dummy demo value
set_setting("bridge_webhook_secret", "bridge-demo-secret-ka7f2q")
set_setting("bridge_app_id", "870575fb-6e8a-4639-9bcc-b136792da234")
set_setting("auto_payout_enabled", True)
set_setting("platform_payout_fee_bps", 200)
set_setting("manual_approval_threshold_pesewas", 5_000_000)


def upsert(chat_id, name, email, dob=None, gender=None, phone=None, region=None,
           admin=False, frozen=False, trust=100, card=None):
    with get_engine().begin() as conn:
        conn.execute(
            text(
                "INSERT INTO users (chat_user_id, chat_username, full_name, email, date_of_birth,"
                " gender, country_code, phone_e164, city_region, profile_completed, wallet_frozen,"
                " trust_score, ghana_card_hash, created_at, updated_at)"
                " VALUES (:c, :u, :n, :e, :dob, :g, 'GH', :p, :r, :pc, :f, :t, :h, now(), now())"
                " ON CONFLICT (chat_user_id) DO UPDATE SET full_name = EXCLUDED.full_name"
            ),
            {"c": chat_id, "u": chat_id, "n": name, "e": email,
             "dob": dob, "g": gender, "p": phone, "r": region,
             "pc": dob is not None, "f": frozen, "t": trust, "h": card},
        )
        row = conn.execute(text("SELECT id FROM users WHERE chat_user_id = :c"), {"c": chat_id}).fetchone()
        if admin:
            conn.execute(
                text("INSERT INTO admin_user_roles (user_id, role, granted_at)"
                     " VALUES (:u, 'SUPER_ADMIN', now()) ON CONFLICT DO NOTHING"),
                {"u": str(row.id)},
            )
    return str(row.id)


def uid_of(chat_id):
    with get_engine().begin() as conn:
        return str(conn.execute(text("SELECT id FROM users WHERE chat_user_id = :c"),
                                {"c": chat_id}).fetchone().id)


DOBR = "1993-04-12"
admin = upsert("admin.kofi", "Kofi Boateng (Admin)", "kofi@riqtit.chat", DOBR, "MALE",
               "+233241000001", "Accra", admin=True)
ama = upsert("chat.ama", "Ama Mensah", "ama@example.com", "1991-06-15", "FEMALE", "+233201000002", "Accra")
kwame = upsert("chat.kwame", "Kwame Asante", "kwame@example.com", "1988-11-02", "MALE", "+233201000003", "Kumasi")
yaa = upsert("chat.yaa", "Yaa Owusu", "yaa@example.com", "1995-01-28", "FEMALE", "+233201000004", "Takoradi")
kwesi = upsert("chat.kwesi", "Kwesi Duah", "kwesi@example.com", "1990-09-19", "MALE", "+233201000005", "Tamale")
abena = upsert("chat.abena", "Abena Gyamfi", "abena@example.com", "1994-03-07", "FEMALE", "+233201000006", None,
               frozen=True, trust=0, card="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
upsert("chat.google.new", "Google User", "newuser@gmail.com")  # incomplete profile
upsert("chat.nana", "Nana Adjei", "nana@example.com", "1992-08-30", "MALE", "+233201000008", None)
upsert("chat.efua", "Efua Badu", "efua@example.com", "1996-12-01", "FEMALE", "+233201000009", None)

# ------------------------------------------------- group 1: ACTIVE (mid-cycle)
CONTRIB = 10000  # GHS 100
g1 = engine.create_group(
    creator_user_id=ama, name="Adehye Susu Circle", visibility="PUBLIC",
    contribution_amount_pesewas=CONTRIB, cadence_days=7,
    deposit_policy="DYNAMIC_SCALED", target_members=5, room_id="GENERAL",
    description="Weekly rotating susu — GHS 100 per cycle, 5 members.",
)
members1 = [ama, kwame, yaa, kwesi, abena]
# security deposits (slots 1-2 early 2.5x, 3-4 middle 1.5x, 5 late 1.0x)
for slot, m in enumerate(members1, start=1):
    dep = int(CONTRIB * engine.slot_multiplier(slot, 5, "DYNAMIC_SCALED"))
    ledger.post_transaction(
        kind="SECURITY_DEPOSIT",
        entries=[
            ledger.Entry(ledger.escrow(), "DEBIT", dep, "security_deposit", g1["group_id"]),
            ledger.Entry(ledger.user_deposit(m, g1["group_id"]), "CREDIT", dep, "security_deposit", g1["group_id"]),
        ],
        idempotency_key=f"demo-deposit:{g1['group_id']}:{m}",
    )
engine.join_group(group_id=g1["group_id"], user_id=kwame)
engine.join_group(group_id=g1["group_id"], user_id=yaa)
engine.join_group(group_id=g1["group_id"], user_id=kwesi)
engine.join_group(group_id=g1["group_id"], user_id=abena)
act = engine.activate_group(group_id=g1["group_id"], actor_user_id=ama)

# cycle 1: everyone but the recipient (Ama) contributes
for m in members1[1:]:
    engine.record_contribution(group_id=g1["group_id"], user_id=m, cycle=1,
                               amount_pesewas=CONTRIB,
                               idempotency_key=f"demo-c1:{g1['group_id']}:{m}")
# settle cycle 1 → payout queued for Ama, reserve accrues
with get_engine().begin() as conn:
    conn.execute(text("UPDATE savings_groups SET cycle_started_at = now() - interval '30 days'"
                      " WHERE id = :g"), {"g": g1["group_id"]})
report = engine.settle_group_cycle(group_id=g1["group_id"])
G1 = g1["group_id"]

# member states: Kwesi pre-payout miss covered; Abena defaulted + frozen
with get_engine().begin() as conn:
    conn.execute(
        text("UPDATE group_memberships SET member_state='WARNING_DELINQUENT',"
             " missed_pre_payout_count=1 WHERE group_id=:g AND user_id=:u"),
        {"g": G1, "u": kwesi},
    )
    conn.execute(
        text("UPDATE group_memberships SET member_state='OPTED_OUT_DEFAULT',"
             " missed_post_payout_count=2, left_at=now() WHERE group_id=:g AND user_id=:u"),
        {"g": G1, "u": abena},
    )
    conn.execute(
        text("INSERT INTO public_group_blacklist (user_id, ghana_card_hash, reason)"
             " VALUES (:u, :h, 'consecutive post-payout default') ON CONFLICT DO NOTHING"),
        {"u": abena, "h": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
    )
    conn.execute(
        text("INSERT INTO slot_takeover_waitlist (group_id, user_id, position, created_at)"
             " VALUES (:g, :u, 1, now()) ON CONFLICT DO NOTHING"),
        {"g": G1, "u": uid_of("chat.nana")},
    )
# mark the cycle-1 payout as completed with a transfer code
with get_engine().begin() as conn:
    conn.execute(
        text("UPDATE payout_queue SET status='COMPLETED', paystack_transfer_code='TRF_demo001',"
             " recipient_code='RCP_demo1', updated_at=now() WHERE group_id=:g AND cycle=1"),
        {"g": G1},
    )

# ------------------------------------------------- group 2: DRAFT (forming)
g2 = engine.create_group(
    creator_user_id=kwame, name="Market Women Traders", visibility="PUBLIC",
    contribution_amount_pesewas=20000, cadence_days=14,
    deposit_policy="DYNAMIC_SCALED", target_members=8, room_id="TRADERS",
    description="Bi-weekly pool for market traders.",
)
engine.join_group(group_id=g2["group_id"], user_id=yaa)

# ------------------------------------------------- group 3: COMPLETED
g3 = engine.create_group(
    creator_user_id=yaa, name="Christmas Savings Club", visibility="PRIVATE",
    contribution_amount_pesewas=50000, cadence_days=30, deposit_policy="FLAT_1X",
    target_members=2, room_id="XMAS",
)
nana_id = uid_of("chat.nana")
engine.join_group(group_id=g3["group_id"], user_id=nana_id)
engine.activate_group(group_id=g3["group_id"], actor_user_id=yaa)
for m in (yaa, nana_id):
    ledger.post_transaction(
        kind="SECURITY_DEPOSIT",
        entries=[
            ledger.Entry(ledger.escrow(), "DEBIT", 50000, "security_deposit", g3["group_id"]),
            ledger.Entry(ledger.user_deposit(m, g3["group_id"]), "CREDIT", 50000, "security_deposit", g3["group_id"]),
        ],
        idempotency_key=f"demo-deposit:{g3['group_id']}:{m}",
    )
engine.record_contribution(group_id=g3["group_id"], user_id=nana_id, cycle=1, amount_pesewas=50000,
                           idempotency_key=f"demo-c1:{g3['group_id']}:{nana_id}")
with get_engine().begin() as conn:
    conn.execute(text("UPDATE savings_groups SET cycle_started_at = now() - interval '40 days'"
                      " WHERE id = :g"), {"g": g3["group_id"]})
engine.settle_group_cycle(group_id=g3["group_id"])
engine.record_contribution(group_id=g3["group_id"], user_id=yaa, cycle=2, amount_pesewas=50000,
                           idempotency_key=f"demo-c2:{g3['group_id']}:{yaa}")
with get_engine().begin() as conn:
    conn.execute(text("UPDATE savings_groups SET cycle_started_at = now() - interval '10 days'"
                      " WHERE id = :g"), {"g": g3["group_id"]})
engine.settle_group_cycle(group_id=g3["group_id"])

# ------------------------------------------------- extra payout-queue variety
with get_engine().begin() as conn:
    conn.execute(
        text("INSERT INTO payout_queue (group_id, cycle, recipient_user_id, amount_pesewas,"
             " fee_pesewas, status, needs_approval, idempotency_key, created_at, updated_at)"
             " VALUES (:g, 4, :u, 6100000, 122000, 'ON_HOLD', TRUE, :k, now(), now())"),
        {"g": G1, "u": kwame, "k": f"demo-hold-{uuid.uuid4().hex[:8]}"},
    )
    conn.execute(
        text("INSERT INTO payout_queue (group_id, cycle, recipient_user_id, amount_pesewas,"
             " fee_pesewas, status, needs_approval, retry_count, last_error, idempotency_key,"
             " created_at, updated_at)"
             " VALUES (:g, 3, :u, 5880000, 117600, 'FAILED', FALSE, 2,"
             " 'Paystack transfer: recipient bank timeout after 3 attempts', :k, now(), now())"),
        {"g": G1, "u": yaa, "k": f"demo-fail-{uuid.uuid4().hex[:8]}"},
    )
    conn.execute(
        text("INSERT INTO payout_queue (group_id, cycle, recipient_user_id, amount_pesewas,"
             " fee_pesewas, status, needs_approval, idempotency_key, created_at, updated_at)"
             " VALUES (:g, 2, :u, 4900000, 98000, 'PENDING', FALSE, :k, now(), now())"),
        {"g": G1, "u": kwesi, "k": f"demo-pend-{uuid.uuid4().hex[:8]}"},
    )

# ------------------------------------------------- merchants + KYC
with get_engine().begin() as conn:
    for name, code, bps in [
        ("Melcom Ghana", "ACCT_MELCOM1", 400),
        ("Palace Supermarket", "ACCT_PALACE9", 500),
        ("Nairobi Spares Ltd", "ACCT_NAIROBI3", 300),
    ]:
        conn.execute(
            text("INSERT INTO partner_merchants (name, paystack_subaccount_code, affiliate_split_bps,"
                 " active, created_at, updated_at) VALUES (:n, :c, :b, TRUE, now(), now())"
                 " ON CONFLICT (paystack_subaccount_code) DO NOTHING"),
            {"n": name, "c": code, "b": bps},
        )
    conn.execute(
        text("INSERT INTO kyc_verifications (user_id, ghana_card_hash, status, created_at)"
             " VALUES (:u, :h, 'PENDING', now()) ON CONFLICT (user_id) DO NOTHING"),
        {"u": uid_of("chat.nana"), "h": "GHA-7123456789-hashdemo01"},
    )
    conn.execute(
        text("INSERT INTO kyc_verifications (user_id, ghana_card_hash, status, created_at)"
             " VALUES (:u, :h, 'PENDING', now()) ON CONFLICT (user_id) DO NOTHING"),
        {"u": uid_of("chat.efua"), "h": "GHA-7345678901-hashdemo02"},
    )

# ------------------------------------------------- goal savings for Ama
with get_engine().begin() as conn:
    gid = conn.execute(
        text("INSERT INTO savings_goals (user_id, name, target_pesewas, state, target_date)"
             " VALUES (:u, 'Shop Expansion Fund', 500000, 'ACTIVE', CURRENT_DATE + 120)"
             " RETURNING id"),
        {"u": ama},
    ).fetchone().id
ledger.post_transaction(
    kind="GOAL_DEPOSIT",
    entries=[
        ledger.Entry(ledger.escrow(), "DEBIT", 180000, "goal_deposit", str(gid)),
        ledger.Entry(ledger.user_savings(ama), "CREDIT", 180000, "goal_deposit", str(gid)),
    ],
    idempotency_key=f"demo-goal:{gid}",
)

print("Seed complete.")
print("ADMIN_USER_ID:", admin)
print("GROUP1_ID:", G1)
print("ledger reconciliation delta:", ledger.telemetry_totals()["reconciliation_delta_pesewas"])
