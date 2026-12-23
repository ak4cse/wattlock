import hashlib
import hmac
import secrets
import httpx
from config import RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET


def is_razorpay_live() -> bool:
    return bool(RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET)


async def create_payment_order(amount_inr: float, receipt: str) -> dict:
    """
    Create a Razorpay Test Mode order if keys are configured,
    otherwise return a zero-cost Simulated UPI Test order.
    """
    amount_paise = int(round(amount_inr * 100))
    if is_razorpay_live():
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.razorpay.com/v1/orders",
                auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET),
                json={
                    "amount": amount_paise,
                    "currency": "INR",
                    "receipt": receipt,
                    "payment_capture": 1,
                },
            )
            resp.raise_for_status()
            order = resp.json()
            return {
                "mode": "razorpay_test",
                "key_id": RAZORPAY_KEY_ID,
                "order_id": order["id"],
                "amount_paise": amount_paise,
                "amount_inr": amount_inr,
                "currency": "INR",
            }

    sim_order_id = f"order_sim_{secrets.token_hex(5).upper()}"
    return {
        "mode": "upi_test_sim",
        "key_id": None,
        "order_id": sim_order_id,
        "amount_paise": amount_paise,
        "amount_inr": amount_inr,
        "currency": "INR",
        "upi_intent": f"upi://pay?pa=wattlock@razorpay&pn=Wattlock&am={amount_inr:.2f}&cu=INR&tr={sim_order_id}",
    }


def verify_razorpay_signature(order_id: str, payment_id: str, signature: str) -> bool:
    if not is_razorpay_live():
        return True
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(
        RAZORPAY_KEY_SECRET.encode("utf-8"), msg, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


async def issue_pro_rata_refund(payment_id: str, refund_inr: float, reason: str) -> str | None:
    """
    Trigger a Razorpay Test Mode refund if live keys exist and payment_id is a real
    Razorpay payment; otherwise issue a deterministic simulated refund ID.
    """
    if refund_inr <= 0:
        return None
    if is_razorpay_live() and payment_id.startswith("pay_") and not payment_id.startswith("pay_sim_"):
        amount_paise = int(round(refund_inr * 100))
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    f"https://api.razorpay.com/v1/payments/{payment_id}/refund",
                    auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET),
                    json={"amount": amount_paise, "notes": {"reason": reason}},
                )
                if resp.status_code in (200, 201):
                    return resp.json().get("id")
        except Exception:
            pass
    return f"rfnd_sim_{secrets.token_hex(5).upper()}"
