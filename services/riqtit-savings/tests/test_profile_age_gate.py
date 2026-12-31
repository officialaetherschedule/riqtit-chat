"""§10: under-18 signups fail at API and DB levels; partial OAuth signups are
gated (HTTP 428) until profile completion."""
from datetime import date

import pytest
from sqlalchemy import text

from app.db import get_engine


class TestAgeGate:
    def test_underage_rejected_403_at_api(self, user):
        dob = date.today().replace(year=date.today().year - 17)
        response = user.put("/me/profile", json={
            "full_name": "Too Young", "date_of_birth": dob.isoformat(),
            "gender": "MALE", "country_code": "GH", "phone_e164": "+233201111111",
        })
        assert response.status_code == 403
        assert response.json()["detail"]["error"] == "ERR_UNDERAGE_USER_FORBIDDEN"

    def test_underage_rejected_by_database_check(self, user):
        with pytest.raises(Exception, match="users_adult_only"):
            with get_engine().begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (chat_user_id, full_name, date_of_birth, profile_completed,"
                        " created_at, updated_at) VALUES ('db-test-u18', 'DB Underage',"
                        " CURRENT_DATE - INTERVAL '17 years', FALSE, now(), now())"
                    )
                )

    def test_exactly_18_is_accepted(self, user):
        dob = date.today().replace(year=date.today().year - 18)
        response = user.put("/me/profile", json={
            "full_name": "Just Adult", "date_of_birth": dob.isoformat(),
            "gender": "FEMALE", "country_code": "GH", "phone_e164": "+233202222222",
        })
        assert response.status_code == 200

    def test_invalid_phone_and_gender_rejected(self, user):
        response = user.put("/me/profile", json={
            "full_name": "Bad Phone", "date_of_birth": "1990-01-01",
            "gender": "OTHER", "country_code": "GH", "phone_e164": "0201234567",
        })
        assert response.status_code == 422


class TestProgressiveProfile:
    def test_incomplete_profile_blocked_from_financial_endpoints(self, incomplete_user):
        response = incomplete_user.post("/groups", json={
            "name": "Blocked Group", "visibility": "PRIVATE",
            "contribution_amount_pesewas": 5000, "cadence_days": 7, "target_members": 3,
        })
        assert response.status_code == 428
        body = response.json()["detail"]
        assert body["error"] == "ERR_PROFILE_INCOMPLETE"
        assert "date_of_birth" in body["missing_fields"]

        response = incomplete_user.post("/savings/goals", json={
            "name": "Blocked Goal", "target_pesewas": 10000,
        })
        assert response.status_code == 428

    def test_completion_unblocks_financial_endpoints(self, incomplete_user):
        response = incomplete_user.put("/me/profile", json={
            "full_name": "Google User", "date_of_birth": "1992-02-02",
            "gender": "PREFER_NOT_TO_SAY", "country_code": "GH",
            "phone_e164": "+233203333333", "city_region": "Kumasi",
        })
        assert response.status_code == 200
        response = incomplete_user.post("/savings/goals", json={
            "name": "Now Allowed", "target_pesewas": 10000,
        })
        assert response.status_code == 201

    def test_messaging_style_signup_stores_google_fields(self, incomplete_user):
        """Google OAuth signups keep chat working and land in the users table
        with profile_completed = FALSE (spec §4.2)."""
        with get_engine().begin() as conn:
            row = conn.execute(
                text("SELECT full_name, email, profile_completed, date_of_birth"
                     " FROM users WHERE id = :u"),
                {"u": incomplete_user.user_id},
            ).fetchone()
        assert row.full_name == "Google User"
        assert row.email == "google-user@example.com"
        assert row.profile_completed is False
        assert row.date_of_birth is None
