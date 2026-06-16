"""
Reusable FastAPI dependencies for authentication and authorization.

Usage:
    @router.get("/protected")
    async def protected(user: dict = Depends(require_auth)):
        ...

    @router.get("/admin-only")
    async def admin(user: dict = Depends(require_scope("admin"))):
        ...
"""
from typing import Callable

from fastapi import Depends, HTTPException, Request, status


def require_auth(request: Request) -> dict:
    """
    Dependency that ensures the request has an authenticated session.

    Returns the user dict stored in the session, or raises 401.
    The user dict shape (set in auth.py callback):
        {
            "sub":      "google-user-id or github:username",
            "email":    "user@example.com",
            "name":     "Display Name",
            "provider": "google" | "github",
            "picture":  "https://...",   # optional
            "scopes":   ["openid", "profile", "email"],
        }
    """
    user = request.session.get("user")
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated. Please log in.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_scope(scope: str) -> Callable:
    """
    Factory that returns a dependency checking for a specific scope.

    Example:
        @router.get("/admin")
        async def admin_endpoint(user: dict = Depends(require_scope("admin"))):
            ...

    Note: In Phase 1 scopes come from the IdP (openid/profile/email) or are
    custom scopes we assign ourselves based on business logic. Phase 2 will
    enforce these via JWT claims in the Go gateway.
    """
    def _check(user: dict = Depends(require_auth)) -> dict:
        user_scopes = user.get("scopes", [])
        if scope not in user_scopes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Scope '{scope}' required.",
            )
        return user

    return _check
