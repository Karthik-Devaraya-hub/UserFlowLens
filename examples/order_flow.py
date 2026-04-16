"""Simple order-processing flow — used to demonstrate FlowLens validation.

Endpoint: POST /orders
Happy path  → place order → charge card → send confirmation → 200 OK
Error paths → 422 missing fields | 401 unauthenticated | 402 payment failed
             | 409 out of stock
"""
from __future__ import annotations


# ---------------------------------------------------------------------------
# Minimal stubs so the file is importable without any web framework installed
# ---------------------------------------------------------------------------

class HTTPException(Exception):
    def __init__(self, status_code: int, detail: str = "") -> None:
        self.status_code = status_code
        self.detail = detail


class FastAPI:
    def post(self, path: str, **kw):
        def decorator(fn):
            return fn
        return decorator


app = FastAPI()

# ---------------------------------------------------------------------------
# In-memory "database"
# ---------------------------------------------------------------------------

_inventory: dict[str, int] = {"widget": 5, "gadget": 0}
_sessions: dict[str, str] = {"tok-alice": "alice"}


# ---------------------------------------------------------------------------
# Helper functions (called from the endpoint)
# ---------------------------------------------------------------------------

def _authenticate(token: str | None) -> str:
    """Validate bearer token; return username or raise 401."""
    if not token or token not in _sessions:
        raise HTTPException(status_code=401, detail="unauthenticated")
    return _sessions[token]


def _validate_order(body: dict) -> None:
    """Ensure required fields are present; raise 422 if not."""
    if not body.get("item") or not body.get("qty"):
        raise HTTPException(status_code=422, detail="item and qty required")
    if not isinstance(body["qty"], int) or body["qty"] <= 0:
        raise HTTPException(status_code=422, detail="qty must be a positive integer")


def _check_stock(item: str, qty: int) -> None:
    """Raise 409 if requested quantity exceeds available stock."""
    available = _inventory.get(item, 0)
    if available < qty:
        raise HTTPException(status_code=409, detail=f"only {available} in stock")


def _charge_card(token: str, amount_usd: float) -> str:
    """Simulate a payment charge; raise 402 if payment fails."""
    if amount_usd <= 0:
        raise HTTPException(status_code=402, detail="invalid charge amount")
    # In production: call payment gateway here
    return f"charge-{token}-{int(amount_usd * 100)}"


def _send_confirmation(username: str, item: str, qty: int, charge_id: str) -> None:
    """Send an order-confirmation email (fire-and-forget; logged on failure)."""
    # In production: queue an email task
    pass


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@app.post("/orders")
def place_order(body: dict, token: str | None = None) -> dict:
    """POST /orders — place a new order.

    Flow:
      1. Authenticate caller          → 401 if token missing/invalid
      2. Validate request body        → 422 if fields missing/malformed
      3. Check inventory              → 409 if out of stock
      4. Charge payment card          → 402 if payment fails
      5. Decrement inventory
      6. Send confirmation email      (best-effort, no error raised)
      7. Return 200 with order summary
    """
    # Step 1 — auth
    username = _authenticate(token)

    # Step 2 — validate
    _validate_order(body)

    item: str = body["item"]
    qty: int = body["qty"]
    price_per_unit: float = body.get("price_usd", 9.99)

    # Step 3 — stock check
    _check_stock(item, qty)

    # Step 4 — payment
    amount = price_per_unit * qty
    charge_id = _charge_card(token, amount)  # type: ignore[arg-type]

    # Step 5 — decrement inventory
    _inventory[item] -= qty

    # Step 6 — confirmation (best-effort)
    _send_confirmation(username, item, qty, charge_id)

    # Step 7 — success
    return {
        "status": "placed",
        "item": item,
        "qty": qty,
        "charge_id": charge_id,
        "total_usd": amount,
    }
