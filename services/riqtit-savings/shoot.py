"""Screenshot walkthrough: every Savings Engine page, seeded demo data."""
import os
import pathlib
import sys

sys.path.insert(0, os.path.dirname(__file__))
os.environ["DATABASE_URL"] = "postgresql+psycopg2://riqtit:riqtit@localhost:5433/riqtit_savings"
os.environ["MASTER_ENCRYPTION_KEY"] = open("/tmp/demo_key").read().strip()
os.environ["APP_BASE_URL"] = "http://localhost:8000"
os.environ["CHAT_INTERNAL_URL"] = "http://localhost:3000"
os.environ["CHAT_OAUTH_CLIENT_ID"] = "demo"
os.environ["CHAT_OAUTH_CLIENT_SECRET"] = "demo"

from sqlalchemy import text  # noqa: E402

from app import auth  # noqa: E402
from app.db import get_engine  # noqa: E402

BASE = "http://localhost:8000"
OUT = pathlib.Path("/tmp/shots")
OUT.mkdir(exist_ok=True)

with get_engine().begin() as conn:
    admin_id = conn.execute(text("SELECT id FROM users WHERE chat_user_id='admin.kofi'")).fetchone().id
    member_id = conn.execute(text("SELECT id FROM users WHERE chat_user_id='chat.ama'")).fetchone().id
    fresh_id = conn.execute(text("SELECT id FROM users WHERE chat_user_id='chat.google.new'")).fetchone().id
    g1 = conn.execute(text("SELECT id FROM savings_groups WHERE name='Adehye Susu Circle'")).fetchone().id
    g2 = conn.execute(text("SELECT id FROM savings_groups WHERE name='Market Women Traders'")).fetchone().id
    g3 = conn.execute(text("SELECT id FROM savings_groups WHERE name='Christmas Savings Club'")).fetchone().id

admin_token = auth.create_session_token(str(admin_id), "admin.kofi", ["SUPER_ADMIN"])
member_token = auth.create_session_token(str(member_id), "chat.ama", [])
fresh_token = auth.create_session_token(str(fresh_id), "chat.google.new", [])

from playwright.sync_api import sync_playwright  # noqa: E402


def shot(page, name, path, full=False, width=1440, height=900):
    page.goto(f"{BASE}{path}", wait_until="networkidle")
    page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / name), full_page=full)
    print("✓", name)


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, executable_path="/home/z/.cache/ms-playwright/chromium_headless_shell-1200/chrome-headless-shell-linux64/chrome-headless-shell")

    # ---------------- admin session ----------------
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_cookies([{
        "name": auth.COOKIE_NAME, "value": admin_token, "url": BASE,
        "httpOnly": True, "sameSite": "Lax",
    }])
    page = ctx.new_page()

    shot(page, "01-admin-dashboard.png", "/admin")
    shot(page, "02-admin-settings.png", "/admin/settings", full=True)
    shot(page, "03-admin-payouts-all.png", "/admin/payouts", full=True)
    shot(page, "04-admin-payouts-failed.png", "/admin/payouts?status=FAILED", full=True)
    shot(page, "05-admin-payouts-onhold.png", "/admin/payouts?status=ON_HOLD", full=True)
    shot(page, "06-admin-groups.png", "/admin/groups")
    shot(page, f"07-admin-group-active.png", f"/admin/groups/{g1}", full=True)
    shot(page, f"08-admin-group-draft.png", f"/admin/groups/{g2}")
    shot(page, f"09-admin-group-completed.png", f"/admin/groups/{g3}")
    shot(page, "10-admin-merchants.png", "/admin/merchants")
    shot(page, "11-admin-kyc.png", "/admin/kyc")
    shot(page, "12-admin-audit.png", "/admin/audit", full=True)
    shot(page, "13-admin-audit-filtered.png", "/admin/audit?action=PAYOUT")
    shot(page, "14-api-docs-openapi.png", "/docs")
    shot(page, "15-healthz.png", "/healthz")

    # mobile responsive
    mob = browser.new_context(viewport={"width": 390, "height": 844},
                              device_scale_factor=1, is_mobile=True)
    mob.add_cookies([{
        "name": auth.COOKIE_NAME, "value": admin_token, "url": BASE,
        "httpOnly": True, "sameSite": "Lax",
    }])
    mp = mob.new_page()
    mp.goto(f"{BASE}/admin", wait_until="networkidle")
    mp.wait_for_timeout(400)
    mp.screenshot(path=str(OUT / "16-admin-dashboard-mobile.png"))
    print("✓ 16-admin-dashboard-mobile.png")
    mob.close()

    # ---------------- member session ----------------
    ctx2 = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx2.add_cookies([{
        "name": auth.COOKIE_NAME, "value": member_token, "url": BASE,
        "httpOnly": True, "sameSite": "Lax",
    }])
    p2 = ctx2.new_page()
    shot(p2, "17-member-me.png", "/me")
    shot(p2, "18-member-profile.png", "/me/profile")
    shot(p2, "19-member-groups.json.png", "/groups")
    shot(p2, "20-member-goals.json.png", "/savings/goals")
    p2.goto(f"{BASE}/admin", wait_until="networkidle")
    p2.wait_for_timeout(300)
    p2.screenshot(path=str(OUT / "21-member-forbidden-admin.png"))
    print("✓ 21-member-forbidden-admin.png")

    # ---------------- fresh (incomplete profile) session ----------------
    ctx3 = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx3.add_cookies([{
        "name": auth.COOKIE_NAME, "value": fresh_token, "url": BASE,
        "httpOnly": True, "sameSite": "Lax",
    }])
    p3 = ctx3.new_page()
    p3.goto(f"{BASE}/groups", wait_until="networkidle")
    p3.wait_for_timeout(300)
    p3.screenshot(path=str(OUT / "22-incomplete-profile-gated.png"))
    print("✓ 22-incomplete-profile-gated.png")

    # ---------------- public pages (no session) ----------------
    ctx4 = browser.new_context(viewport={"width": 1440, "height": 900})
    p4 = ctx4.new_page()
    shot(p4, "23-legal-terms.png", "/legal/terms", full=True)
    shot(p4, "24-legal-privacy.png", "/legal/privacy", full=True)

    browser.close()

print(f"\n{len(list(OUT.glob('*.png')))} screenshots in {OUT}")
