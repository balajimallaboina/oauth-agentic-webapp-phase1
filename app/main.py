"""
Phase 1 — OAuth/OIDC + CrewAI Learning Sandbox
================================================
Entry point. Wires together:
  - Session middleware (server-side sessions via signed cookies)
  - Authlib OAuth registry (Google + GitHub)
  - Routers: /auth/* and /agents/*
"""
from contextlib import asynccontextmanager

from authlib.integrations.starlette_client import OAuth
from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import RedirectResponse

from app.config import settings
from app.routers import auth as auth_router
from app.routers import agents as agents_router


# ── OAuth registry ────────────────────────────────────────────────────────────

oauth = OAuth()

if settings.google_enabled:
    oauth.register(
        name="google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={
            "scope": "openid profile email",
        },
    )

if settings.github_enabled:
    oauth.register(
        name="github",
        client_id=settings.github_client_id,
        client_secret=settings.github_client_secret,
        authorize_url="https://github.com/login/oauth/authorize",
        access_token_url="https://github.com/login/oauth/access_token",
        api_base_url="https://api.github.com/",
        client_kwargs={"scope": "read:user user:email"},
    )


# ── App factory ───────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.oauth = oauth
    yield


app = FastAPI(
    title="OAuth/OIDC + CrewAI Sandbox",
    description="Phase 1 learning project — auth fundamentals with agentic AI",
    version="0.1.0",
    lifespan=lifespan,
)

# SessionMiddleware:
# - same_site="lax" allows the session cookie to be sent on top-level redirects
#   (like the redirect back from Google), but blocks it on cross-site sub-requests.
# - https_only=False is required for http://localhost dev work.
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.app_secret_key,
    session_cookie="session",
    max_age=3600,
    same_site="lax",
    https_only=False,
)

templates = Jinja2Templates(directory="app/templates")
app.state.templates = templates

app.include_router(auth_router.router)
app.include_router(agents_router.router)


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/")
async def index(request: Request):
    user = request.session.get("user")
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "user": user,
            "google_enabled": settings.google_enabled,
            "github_enabled": settings.github_enabled,
        },
    )


@app.get("/dashboard")
async def dashboard(request: Request):
    """
    Redirect target after successful OAuth callback.
    If the session is valid, forward to /agents/; otherwise back to login.
    """
    user = request.session.get("user")
    if not user:
        return RedirectResponse(url="/")
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request, "user": user},
    )
