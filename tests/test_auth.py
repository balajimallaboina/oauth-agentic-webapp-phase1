"""
Tests for auth middleware (require_auth, require_scope).
Run with: pytest tests/ -v
"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

from app.middleware.auth import require_auth, require_scope
from fastapi import Depends
from fastapi.responses import JSONResponse


# ── Minimal test app ──────────────────────────────────────────────────────────

def make_app(session_data: dict = None) -> FastAPI:
    """Creates a tiny FastAPI app and pre-populates the session."""
    app = FastAPI()
    app.add_middleware(SessionMiddleware, secret_key="test-secret")

    @app.get("/protected")
    def protected(user: dict = Depends(require_auth)):
        return {"user": user}

    @app.get("/scoped")
    def scoped(user: dict = Depends(require_scope("admin"))):
        return {"user": user}

    @app.get("/seed-session")
    def seed_session(request_obj):
        # Helper to inject session data in tests
        pass

    return app


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_require_auth_no_session():
    """Should return 401 when no session exists."""
    from fastapi.testclient import TestClient
    app = make_app()
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/protected")
    assert resp.status_code == 401


def test_require_auth_with_session():
    """Should return 200 with user dict when session is valid."""
    app = make_app()

    # Inject a route that seeds the session, then we call /protected
    @app.get("/login-stub")
    def login_stub(request):
        request.session["user"] = {
            "sub": "123",
            "email": "test@example.com",
            "name": "Test User",
            "provider": "google",
            "scopes": ["openid", "profile", "email"],
        }
        return {"ok": True}

    client = TestClient(app)
    client.get("/login-stub")           # seed the session cookie
    resp = client.get("/protected")
    assert resp.status_code == 200
    assert resp.json()["user"]["email"] == "test@example.com"


def test_require_scope_missing():
    """Should return 403 when session exists but scope is not present."""
    app = make_app()

    @app.get("/login-stub")
    def login_stub(request):
        request.session["user"] = {
            "sub": "456",
            "email": "user@example.com",
            "name": "Regular User",
            "provider": "github",
            "scopes": ["profile", "email"],   # no 'admin' scope
        }
        return {"ok": True}

    client = TestClient(app)
    client.get("/login-stub")
    resp = client.get("/scoped")
    assert resp.status_code == 403
    assert "admin" in resp.json()["detail"]


def test_require_scope_present():
    """Should return 200 when required scope is in the session."""
    app = make_app()

    @app.get("/login-stub")
    def login_stub(request):
        request.session["user"] = {
            "sub": "789",
            "email": "admin@example.com",
            "name": "Admin User",
            "provider": "google",
            "scopes": ["openid", "profile", "email", "admin"],
        }
        return {"ok": True}

    client = TestClient(app)
    client.get("/login-stub")
    resp = client.get("/scoped")
    assert resp.status_code == 200
