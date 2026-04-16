"""FastAPI login app fixture — used as E2E test input for FlowLens.

NOT a real server; just a representive Python source file analysed statically.
"""
from __future__ import annotations

from typing import Any


# ---------------------------------------------------------------------------
# Fake dependencies (no real FastAPI runtime required for static analysis)
# ---------------------------------------------------------------------------

class HTTPException(Exception):
    def __init__(self, status_code: int, detail: str = "") -> None:
        self.status_code = status_code
        self.detail = detail


class Depends:
    def __init__(self, dependency: Any) -> None:
        self.dependency = dependency


class FastAPI:
    """Minimal stub so the file is importable without fastapi installed."""

    def post(self, path: str, **kwargs: Any):
        def decorator(fn):
            return fn
        return decorator

    def get(self, path: str, **kwargs: Any):
        def decorator(fn):
            return fn
        return decorator

    def add_middleware(self, middleware_class: Any, **kwargs: Any) -> None:
        pass


app = FastAPI()


# ---------------------------------------------------------------------------
# Fake database dependency
# ---------------------------------------------------------------------------

database: dict[str, dict] = {
    "alice": {"password": "secret123", "role": "admin"},
    "bob": {"password": "hunter2", "role": "user"},
}


def get_db() -> dict[str, dict]:
    """Return the fake in-memory database."""
    return database


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.post("/login")
async def login(
    credentials: dict,
    db: dict = Depends(get_db),  # type: ignore[assignment]
) -> dict:
    """Authenticate a user and return a session token.

    Happy path  → HTTP 200 + token
    Missing body → HTTP 422
    Bad password → HTTP 401
    """
    username = credentials.get("username")
    password = credentials.get("password")

    if not username or not password:
        raise HTTPException(status_code=422, detail="username and password required")

    user = db.get(username)
    if user is None:
        raise HTTPException(status_code=401, detail="user not found")

    if user["password"] != password:
        raise HTTPException(status_code=401, detail="invalid credentials")

    token = f"token-{username}-{len(password)}"
    return {"token": token, "role": user["role"]}


@app.post("/logout")
async def logout(token: str) -> dict:
    """Invalidate an existing session token.

    Traces to: R-2.3 (desired path — returns 200)
                R-3.2.1 (error path — missing token returns 401)
    """
    if not token:
        raise HTTPException(status_code=401, detail="no token provided")
    return {"status": "logged out"}


@app.get("/me")
async def get_current_user(token: str, db: dict = Depends(get_db)) -> dict:  # type: ignore[assignment]
    """Return the profile of the currently authenticated user.

    Desired path  → HTTP 200
    Invalid token → HTTP 401
    """
    if not token or not token.startswith("token-"):
        raise HTTPException(status_code=401, detail="invalid token")
    username = token.split("-")[1]
    user = db.get(username)
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    return {"username": username, "role": user["role"]}
