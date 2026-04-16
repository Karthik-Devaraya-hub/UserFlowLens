"""Flask login app fixture — used as E2E test input for FlowLens.

NOT a real server; just a representative Python source file analysed statically.
"""
from __future__ import annotations

from typing import Any


# ---------------------------------------------------------------------------
# Minimal Flask stub so the file is importable without flask installed
# ---------------------------------------------------------------------------

class JsonifyResult:
    def __init__(self, data: dict, status: int = 200) -> None:
        self.data = data
        self.status = status


def jsonify(data: dict) -> JsonifyResult:
    return JsonifyResult(data)


class Request:
    def get_json(self) -> dict | None:
        return None


request = Request()


class Flask:
    def route(self, path: str, methods: list[str] | None = None, **kwargs: Any):
        def decorator(fn):
            return fn
        return decorator

    def get(self, path: str, **kwargs: Any):
        def decorator(fn):
            return fn
        return decorator

    def post(self, path: str, **kwargs: Any):
        def decorator(fn):
            return fn
        return decorator

    def errorhandler(self, code: int):
        def decorator(fn):
            return fn
        return decorator

    def before_request(self):
        def decorator(fn):
            return fn
        return decorator


app = Flask()

# ---------------------------------------------------------------------------
# Fake in-memory store
# ---------------------------------------------------------------------------

_users: dict[str, str] = {
    "alice": "secret123",
    "bob": "hunter2",
}

_sessions: dict[str, str] = {}


# ---------------------------------------------------------------------------
# Before-request hook
# ---------------------------------------------------------------------------

@app.before_request()
def log_request() -> None:
    """Log incoming request for audit trail."""
    pass  # would call logger in production


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.route("/login", methods=["POST"])
def login() -> tuple[JsonifyResult, int]:
    """Authenticate user and return a token.

    Desired path  → 200 + token
    Missing body  → 422
    Bad creds     → 401
    """
    data = request.get_json()
    if data is None:
        return jsonify({"error": "missing body"}), 422

    username = data.get("username")
    password = data.get("password")
    if not username or not password:
        return jsonify({"error": "username and password required"}), 422

    stored = _users.get(username)
    if stored is None:
        return jsonify({"error": "user not found"}), 401

    if stored != password:
        return jsonify({"error": "invalid credentials"}), 401

    token = f"tok-{username}"
    _sessions[token] = username
    return jsonify({"token": token}), 200


@app.route("/logout", methods=["POST"])
def logout() -> tuple[JsonifyResult, int]:
    """Invalidate a session token.

    Desired path    → 200
    Missing token   → 401
    Unknown token   → 401
    """
    data = request.get_json()
    token = (data or {}).get("token")
    if not token:
        return jsonify({"error": "no token"}), 401
    if token not in _sessions:
        return jsonify({"error": "unknown token"}), 401
    del _sessions[token]
    return jsonify({"status": "logged out"}), 200


@app.route("/me", methods=["GET"])
def get_me() -> tuple[JsonifyResult, int]:
    """Return current user profile.

    Desired path  → 200
    No token      → 401
    """
    data = request.get_json() or {}
    token = data.get("token")
    if not token or token not in _sessions:
        return jsonify({"error": "unauthorized"}), 401
    username = _sessions[token]
    return jsonify({"username": username}), 200


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.errorhandler(401)
def unauthorized(e: Any) -> tuple[JsonifyResult, int]:
    return jsonify({"error": "unauthorized"}), 401


@app.errorhandler(404)
def not_found(e: Any) -> tuple[JsonifyResult, int]:
    return jsonify({"error": "not found"}), 404


@app.errorhandler(500)
def internal_error(e: Any) -> tuple[JsonifyResult, int]:
    return jsonify({"error": "internal server error"}), 500
