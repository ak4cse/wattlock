import hashlib
import hmac
import secrets
from config import WATTLOCK_HMAC_SECRET


def generate_offline_token(socket_id: str, max_watts: int, max_wh: int) -> str:
    """
    Generate an offline-verifiable HMAC-SHA256 token bound to socket_id, max_watts,
    max_wh, and a 4-char anti-replay nonce.

    Format: WL:<socket_id>:<max_watts>:<max_wh>:<nonce>:<sig8>
    Matches the exact verification logic in firmware/sketch.ino (mbedtls HMAC-SHA256).
    """
    nonce = secrets.token_hex(2).upper()  # 4 hex chars
    payload = f"{socket_id}:{max_watts}:{max_wh}:{nonce}"
    digest = hmac.new(
        WATTLOCK_HMAC_SECRET.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest().upper()
    sig8 = digest[:8]
    return f"WL:{payload}:{sig8}"


def verify_offline_token(token: str) -> dict | None:
    """Verify an offline token locally and return parsed fields if valid."""
    parts = token.strip().split(":")
    if len(parts) != 6 or parts[0] != "WL":
        return None
    _, socket_id, max_watts_s, max_wh_s, nonce, sig8 = parts
    payload = f"{socket_id}:{max_watts_s}:{max_wh_s}:{nonce}"
    expected = hmac.new(
        WATTLOCK_HMAC_SECRET.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest().upper()[:8]
    if not hmac.compare_digest(sig8.upper(), expected):
        return None
    return {
        "socket_id": socket_id,
        "max_watts": int(max_watts_s),
        "max_wh": int(max_wh_s),
        "nonce": nonce,
    }
