# Phase 1 — OAuth/OIDC Learning Sandbox

A FastAPI app with Google/GitHub OIDC login, protected routes with scopes, and CrewAI agents accessible post-authentication.

## Stack

| Component | Library |
|-----------|---------|
| Web framework | FastAPI |
| OAuth/OIDC | Authlib |
| AI agents | CrewAI |
| Sessions | itsdangerous (via Starlette) |
| Templates | Jinja2 |

## Project layout

```
phase1/
├── app/
│   ├── main.py            # FastAPI app, session middleware, route inclusion
│   ├── config.py          # Settings from environment variables
│   ├── routers/
│   │   ├── auth.py        # /login, /callback, /logout
│   │   └── agents.py      # /agents/* — protected CrewAI endpoints
│   ├── agents/
│   │   ├── crew.py        # CrewAI crew definition
│   │   └── tools.py       # Custom tools for agents
│   ├── middleware/
│   │   └── auth.py        # require_auth dependency, scope checker
│   └── templates/
│       ├── index.html
│       ├── dashboard.html
│       └── agent_result.html
├── tests/
│   └── test_auth.py
├── .env.example
├── requirements.txt
└── README.md
```

## Quick start

```bash
# 1. Clone and enter
cd phase1

# 2. Create virtualenv
python -m venv .venv && source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy and fill in secrets
cp .env.example .env
# Edit .env with your Google/GitHub OAuth app credentials

# 5. Run
uvicorn app.main:app --reload --port 8000
```

## Setting up OAuth credentials

### Google
1. Go to https://console.developers.google.com/
2. Create a project → APIs & Services → Credentials → OAuth 2.0 Client ID
3. Application type: **Web application**
4. Authorised redirect URI: `http://localhost:8000/auth/callback/google`
5. Copy Client ID and Client Secret to `.env`

### GitHub
1. Go to https://github.com/settings/developers → New OAuth App
2. Homepage URL: `http://localhost:8000`
3. Callback URL: `http://localhost:8000/auth/callback/github`
4. Copy Client ID and Client Secret to `.env`

## Key learning concepts

- **Authorization Code Flow**: browser → your app → IdP → callback with `code` → exchange for tokens
- **ID token (JWT)**: signed by IdP, contains user identity claims (`sub`, `email`, `name`)
- **Access token**: used to call IdP APIs (e.g. GitHub API), NOT sent to your own backend
- **Session**: your app stores user info server-side after validating the ID token
- **Scopes**: `openid profile email` are standard OIDC scopes; you add custom ones for your routes
- **Protected route**: FastAPI `Depends(require_auth)` — rejects unauthenticated requests with 401/redirect
