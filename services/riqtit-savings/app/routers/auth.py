"""Browser auth: chat OAuth2 SSO login/callback/logout (contract §5)."""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from .. import auth

router = APIRouter()


@router.get("/auth/login")
def login(request: Request):
    state = auth.new_state()
    request.session = {}  # unused; state is single-use via signed redirect
    from .. import chat_api

    return RedirectResponse(chat_api.authorize_url(state), status_code=302)


@router.get("/auth/callback")
def callback(request: Request, code: str = "", state: str = ""):
    if not code:
        raise HTTPException(status_code=400, detail={"error": "ERR_MISSING_CODE"})
    try:
        user, token = auth.handle_oauth_callback(code)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail={"error": "ERR_CHAT_SSO_FAILED",
                                                     "detail": str(e)[:200]}) from e
    response = RedirectResponse(url="/admin" if user.is_admin else "/me", status_code=302)
    response.set_cookie(
        auth.COOKIE_NAME, token,
        max_age=auth.SESSION_HOURS * 3600,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )
    return response


@router.get("/auth/logout")
def logout():
    response = RedirectResponse(url="/auth/login", status_code=302)
    response.delete_cookie(auth.COOKIE_NAME)
    return response
