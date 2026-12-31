"""Client for the Riqtit chat server: OAuth2 authorization server + REST API."""
import httpx

from .config import get_settings


class ChatAPIError(Exception):
    pass


def _base() -> str:
    return get_settings().chat_internal_url.rstrip("/")


def authorize_url(state: str) -> str:
    s = get_settings()
    return (
        f"{_base()}/oauth/authorize?response_type=code"
        f"&client_id={s.chat_oauth_client_id}"
        f"&redirect_uri={s.oauth_redirect_uri}"
        f"&state={state}"
    )


def exchange_code(code: str) -> dict:
    """authorization_code grant with client_secret_post (confidential client)."""
    s = get_settings()
    with httpx.Client(timeout=15) as client:
        resp = client.post(
            f"{_base()}/oauth/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": s.chat_oauth_client_id,
                "client_secret": s.chat_oauth_client_secret,
                "redirect_uri": s.oauth_redirect_uri,
            },
            headers={"Accept": "application/json"},
        )
    if resp.status_code != 200:
        raise ChatAPIError(f"token exchange failed: {resp.status_code} {resp.text[:200]}")
    return resp.json()


def refresh_token(refresh: str) -> dict:
    s = get_settings()
    with httpx.Client(timeout=15) as client:
        resp = client.post(
            f"{_base()}/oauth/token",
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh,
                "client_id": s.chat_oauth_client_id,
                "client_secret": s.chat_oauth_client_secret,
            },
            headers={"Accept": "application/json"},
        )
    if resp.status_code != 200:
        raise ChatAPIError(f"token refresh failed: {resp.status_code}")
    return resp.json()


def user_info(access_token: str) -> dict:
    with httpx.Client(timeout=15) as client:
        resp = client.get(
            f"{_base()}/oauth/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if resp.status_code != 200:
        raise ChatAPIError(f"userinfo failed: {resp.status_code}")
    return resp.json()


def me(access_token: str) -> dict:
    """GET /api/v1/me with the user's bearer token — returns username + roles."""
    with httpx.Client(timeout=15) as client:
        resp = client.get(
            f"{_base()}/api/v1/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if resp.status_code != 200:
        raise ChatAPIError(f"/api/v1/me failed: {resp.status_code}")
    return resp.json().get("me", {})
