"""
Agents router: /agents/*

All endpoints here are protected — they require an authenticated session.
This is where the CrewAI integration lives in Phase 1.

In Phase 2, this becomes a standalone Python microservice behind the Go gateway.
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.middleware.auth import require_auth, require_scope
from app.agents.crew import run_research_crew, run_summary_crew

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("/", dependencies=[Depends(require_auth)])
async def agents_index(request: Request, user: dict = Depends(require_auth)):
    """Dashboard for available agent tasks — requires login."""
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request, "user": user},
    )


@router.post("/research")
async def research_agent(
    request: Request,
    user: dict = Depends(require_auth),   # 401 if not logged in
):
    """
    Triggers a CrewAI research crew.
    Requires: authenticated session (any logged-in user).
    """
    body = await request.json()
    topic = body.get("topic", "artificial intelligence trends")

    result = await run_research_crew(topic=topic, user=user)

    return {
        "status": "completed",
        "topic": topic,
        "requested_by": user["email"],
        "result": result,
    }


@router.post("/summarize")
async def summarize_agent(
    request: Request,
    user: dict = Depends(require_scope("email")),  # 403 if scope missing
):
    """
    Triggers a CrewAI summarization crew.
    Requires: 'email' scope (demonstrates scope-based authorization).
    In practice you'd use a custom scope like 'agents:summarize'.
    """
    body = await request.json()
    text = body.get("text", "")
    if not text:
        return {"error": "No text provided"}

    result = await run_summary_crew(text=text, user=user)

    return {
        "status": "completed",
        "requested_by": user["email"],
        "result": result,
    }


@router.get("/me")
async def whoami(user: dict = Depends(require_auth)):
    """Debug endpoint — shows what's in the session."""
    return user
