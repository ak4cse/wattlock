import asyncio
import secrets
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import CORS_ORIGINS, MQTT_BROKER, MQTT_TOPIC_PREFIX, TIERS
from crypto_tokens import generate_offline_token, verify_offline_token
import database as db
from mqtt_bridge import mqtt_bridge
from payments import (
    create_payment_order,
    is_razorpay_live,
    issue_pro_rata_refund,
    verify_razorpay_signature,
)


class ConnectionManager:
    def __init__(self) -> None:
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, message: dict) -> None:
        dead: list[WebSocket] = []
        for ws in self.active:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


ws_manager = ConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    loop = asyncio.get_running_loop()
    mqtt_bridge.start(loop, ws_manager.broadcast)
    yield


app = FastAPI(title="Wattlock API", version="1.0.0", lifespan=lifespan)

origins = ["*"] if CORS_ORIGINS == "*" else [o.strip() for o in CORS_ORIGINS.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateOrderReq(BaseModel):
    socket_id: str
    tier_id: str


class VerifyPaymentReq(BaseModel):
    socket_id: str
    tier_id: str
    order_id: str
    payment_id: str | None = None
    signature: str | None = None


class SimTelemetryReq(BaseModel):
    watts: float | None = None
    wh: float | None = None
    event: str | None = None


class VerifyTokenReq(BaseModel):
    token: str


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "mqtt_connected": mqtt_bridge.connected,
        "mqtt_broker": MQTT_BROKER,
        "mqtt_prefix": MQTT_TOPIC_PREFIX,
        "payment_mode": "razorpay_test" if is_razorpay_live() else "upi_test_sim",
    }


@app.get("/api/tiers")
def get_tiers():
    return list(TIERS.values())


@app.get("/api/sockets")
def get_sockets():
    return db.list_sockets()


@app.get("/api/sockets/{socket_id}")
def get_socket(socket_id: str):
    sock = db.get_socket(socket_id)
    if not sock:
        raise HTTPException(status_code=404, detail="Socket not found")
    return sock


@app.post("/api/payments/create-order")
async def create_order(req: CreateOrderReq):
    sock = db.get_socket(req.socket_id)
    if not sock:
        raise HTTPException(status_code=404, detail="Socket not found")
    if sock["active_session_id"]:
        raise HTTPException(status_code=409, detail="Socket already has an active session")
    tier = TIERS.get(req.tier_id)
    if not tier:
        raise HTTPException(status_code=400, detail="Invalid tier_id")

    receipt = f"wl_{req.socket_id}_{secrets.token_hex(4)}"
    order = await create_payment_order(tier["price_inr"], receipt)
    return {"order": order, "tier": tier, "socket": sock}


@app.post("/api/payments/verify")
async def verify_and_unlock(req: VerifyPaymentReq):
    sock = db.get_socket(req.socket_id)
    if not sock:
        raise HTTPException(status_code=404, detail="Socket not found")
    tier = TIERS.get(req.tier_id)
    if not tier:
        raise HTTPException(status_code=400, detail="Invalid tier_id")

    payment_id = req.payment_id or f"pay_sim_{secrets.token_hex(5).upper()}"
    signature = req.signature or ""
    if not verify_razorpay_signature(req.order_id, payment_id, signature):
        raise HTTPException(status_code=400, detail="Invalid Razorpay payment signature")

    # If a previous session was somehow active, settle it first
    if sock["active_session_id"]:
        db.settle_session(sock["active_session_id"], "COMPLETED", "Superseded by new session")

    session_id = f"SES-{secrets.token_hex(4).upper()}"
    offline_token = generate_offline_token(req.socket_id, tier["max_watts"], tier["max_wh"])

    session = db.create_session_record(
        {
            "id": session_id,
            "socket_id": req.socket_id,
            "tier_id": tier["id"],
            "tier_name": tier["name"],
            "max_watts": tier["max_watts"],
            "max_wh": tier["max_wh"],
            "duration_sec": tier["duration_sec"],
            "amount_paid": tier["price_inr"],
            "payment_mode": "razorpay_test" if is_razorpay_live() else "upi_test_sim",
            "payment_id": payment_id,
            "offline_token": offline_token,
        }
    )

    mqtt_bridge.publish_command(
        req.socket_id,
        {
            "cmd": "UNLOCK",
            "session_id": session_id,
            "max_watts": tier["max_watts"],
            "max_wh": tier["max_wh"],
            "duration_sec": tier["duration_sec"],
            "price_inr": tier["price_inr"],
        },
    )

    updated_sock = db.get_socket(req.socket_id)
    await ws_manager.broadcast(
        {"type": "session_started", "session": session, "socket": updated_sock}
    )
    return {"session": session, "socket": updated_sock}


@app.post("/api/sessions/{session_id}/stop")
async def stop_session(session_id: str):
    sess = db.get_session(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    if sess["status"] != "ACTIVE":
        return {"session": sess, "socket": db.get_socket(sess["socket_id"])}

    ratio = min(1.0, max(0.0, sess["wh_used"] / max(1, sess["max_wh"])))
    refund_amt = round(max(0.0, sess["amount_paid"] * (1.0 - ratio)), 2)
    rfnd_id = await issue_pro_rata_refund(
        sess["payment_id"], refund_amt, "User stopped session early"
    )
    settled = db.settle_session(
        session_id,
        "REFUNDED_EARLY",
        f"User stopped early. Auto-refunded ₹{refund_amt:.2f} for unused energy.",
        refund_id=rfnd_id,
    )
    mqtt_bridge.publish_command(sess["socket_id"], {"cmd": "LOCK", "reason": "MANUAL_STOP"})
    updated_sock = db.get_socket(sess["socket_id"])
    await ws_manager.broadcast(
        {"type": "session_settled", "session": settled, "socket": updated_sock}
    )
    return {"session": settled, "socket": updated_sock}


@app.post("/api/sockets/{socket_id}/simulate-outage")
async def simulate_outage(socket_id: str):
    sock = db.get_socket(socket_id)
    if not sock:
        raise HTTPException(status_code=404, detail="Socket not found")
    active = sock.get("active_session")
    if not active:
        raise HTTPException(status_code=400, detail="No active session on this socket")

    ratio = min(1.0, max(0.0, active["wh_used"] / max(1, active["max_wh"])))
    refund_amt = round(max(0.0, active["amount_paid"] * (1.0 - ratio)), 2)
    rfnd_id = await issue_pro_rata_refund(
        active["payment_id"], refund_amt, "Grid power outage pro-rata refund"
    )
    msg = (
        f"Grid power outage detected on {socket_id}. "
        f"Checkpointed {active['wh_used']} Wh; auto-refunded ₹{refund_amt:.2f}."
    )
    settled = db.settle_session(
        active["id"], "OUTAGE_REFUND", msg, refund_id=rfnd_id
    )
    alert = db.record_alert(socket_id, "OUTAGE_REFUND", msg)
    mqtt_bridge.publish_command(socket_id, {"cmd": "LOCK", "reason": "GRID_OUTAGE"})
    updated_sock = db.get_socket(socket_id)
    await ws_manager.broadcast(
        {
            "type": "session_settled",
            "session": settled,
            "alert": alert,
            "socket": updated_sock,
        }
    )
    return {"session": settled, "alert": alert, "socket": updated_sock}


@app.post("/api/sockets/{socket_id}/simulate-telemetry")
async def simulate_telemetry(socket_id: str, req: SimTelemetryReq):
    """
    Allows testing or demoing telemetry, fraud trips, and tamper alerts
    directly through the exact same handler used by MQTT.
    """
    sock = db.get_socket(socket_id)
    if not sock:
        raise HTTPException(status_code=404, detail="Socket not found")
    if req.event:
        await mqtt_bridge.handle_device_message(
            socket_id, "event", {"event": req.event, "watts": req.watts, "wh": req.wh}
        )
    elif req.watts is not None:
        wh = req.wh if req.wh is not None else sock["session_wh"]
        await mqtt_bridge.handle_device_message(
            socket_id, "telemetry", {"watts": req.watts, "wh": wh}
        )
    return db.get_socket(socket_id)


@app.post("/api/tokens/verify")
def verify_token(req: VerifyTokenReq):
    parsed = verify_offline_token(req.token)
    if not parsed:
        raise HTTPException(status_code=400, detail="Invalid HMAC signature")
    return {"valid": True, "parsed": parsed}


@app.get("/api/ledger")
def get_ledger():
    return db.list_sessions(limit=50)


@app.get("/api/alerts")
def get_alerts():
    return db.list_alerts(limit=30)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
