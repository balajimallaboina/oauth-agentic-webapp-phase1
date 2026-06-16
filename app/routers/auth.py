"""
Auth router: /auth/login/{provider}, /auth/callback/{provider}, /auth/logout

Authorization Code Flow (the "dance"):
  1. GET /auth/login/google
     → redirect to Google's authorization endpoint with:
       client_id, redirect_uri, scope, state (CSRF token), response_type=code
  2. User authenticates at Google, grants consent
  3. Google redirects to GET /auth/callback/google?code=...&state=...
     → we exchange the code for tokens (access_token, id_token, refresh_token)
     → validate the ID token (signature, iss, aud, exp)
     → extract user claims → store in session
  4. Redirect to /dashboard
"""
import httpx
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from starlette.responses import HTMLResponse

from app.config import settings

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Helpers ──────────────────────────────────────────────────────────────────

def _build_user(sub: str, email: str, name: str, provider: str,
                picture: str = "", scopes: list[str] | None = None) -> dict:
    """Canonical user dict stored in the session."""
    return {
        "sub": sub,
        "email": email,
        "name": name,
        "provider": provider,
        "picture": picture,
        "scopes": scopes or ["openid", "profile", "email"],
    }


def _error_page(message: str) -> HTMLResponse:
    """Simple inline error page — avoids a redirect loop on auth failure."""
    return HTMLResponse(
        content=f"""
        <html><body style="font-family:system-ui;padding:2rem;max-width:500px;margin:auto">
        <h2>Authentication error</h2>
        <p style="color:#991b1b;background:#fef2f2;padding:1rem;border-radius:6px">{message}</p>
        <a href="/">← Back to login</a>
        </body></html>
        """,
        status_code=400,
    )


# ── Google ────────────────────────────────────────────────────────────────────

@router.get("/login/google")
async def login_google(request: Request):
    """
    Step 1: Redirect the user to Google's authorization endpoint.
    Authlib stores the `state` value in the session here — the session cookie
    must survive the round-trip to Google and back for CSRF verification to work.
    """
    oauth = request.app.state.oauth
    redirect_uri = f"{settings.app_base_url}/auth/callback/google"
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/callback/google")
async def callback_google(request: Request):
    """
    Step 3: Google redirects back here with ?code=...&state=...
    Authlib verifies state, exchanges code for tokens, and validates the ID token JWT.

    Common failure causes:
      - Session cookie lost between redirect hops (SameSite / https_only mismatch)
      - redirect_uri here doesn't exactly match what's registered in Google Cloud Console
      - Clock skew causing JWT exp validation to fail
    """
    oauth = request.app.state.oauth
    try:
        token = await oauth.google.authorize_access_token(request)
    except Exception as exc:
        # Log the real error — don't silently swallow it
        print(f"[auth] Google callback error: {exc}")
        return _error_page(f"Google login failed: {exc}")
    
    //print("RAW TOKEN:", token)

    userinfo = token.get("userinfo") or {}
    if not userinfo.get("sub"):
        return _error_page("Google returned no user info. Check your OAuth consent screen scopes.")

    user = _build_user(
        sub=userinfo.get("sub", ""),
        email=userinfo.get("email", ""),
        name=userinfo.get("name", ""),
        provider="google",
        picture=userinfo.get("picture", ""),
    )
    request.session["user"] = user
    # 302 (temporary redirect) — correct for post-login redirects
    return RedirectResponse(url="/dashboard", status_code=302)


# ── GitHub ────────────────────────────────────────────────────────────────────

@router.get("/login/github")
async def login_github(request: Request):
    oauth = request.app.state.oauth
    redirect_uri = f"{settings.app_base_url}/auth/callback/github"
    return await oauth.github.authorize_redirect(request, redirect_uri)


@router.get("/callback/github")
async def callback_github(request: Request):
    oauth = request.app.state.oauth
    try:
        token = await oauth.github.authorize_access_token(request)
    except Exception as exc:
        print(f"[auth] GitHub callback error: {exc}")
        return _error_page(f"GitHub login failed: {exc}")

    async with httpx.AsyncClient() as client:
        headers = {
            "Authorization": f"Bearer {token['access_token']}",
            "Accept": "application/vnd.github+json",
        }
        profile_resp = await client.get("https://api.github.com/user", headers=headers)
        email_resp = await client.get("https://api.github.com/user/emails", headers=headers)

    profile = profile_resp.json()
    emails = email_resp.json() if email_resp.status_code == 200 else []
    primary_email = next(
        (e["email"] for e in emails if e.get("primary") and e.get("verified")),
        profile.get("email", ""),
    )

    user = _build_user(
        sub=f"github:{profile['login']}",
        email=primary_email,
        name=profile.get("name") or profile.get("login", ""),
        provider="github",
        picture=profile.get("avatar_url", ""),
        scopes=["profile", "email"],
    )
    request.session["user"] = user
    return RedirectResponse(url="/dashboard", status_code=302)


# ── Logout ────────────────────────────────────────────────────────────────────

@router.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=302)
