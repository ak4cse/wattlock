import asyncio
import json
import threading
import paho.mqtt.client as mqtt
from config import MQTT_BROKER, MQTT_PORT, MQTT_TOPIC_PREFIX
import database as db
from payments import issue_pro_rata_refund


class WattlockMQTTBridge:
    def __init__(self) -> None:
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"wattlock-backend-{id(self)}",
        )
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.connected = False
        self._loop: asyncio.AbstractEventLoop | None = None
        self._broadcast_cb = None

    def start(self, loop: asyncio.AbstractEventLoop, broadcast_cb) -> None:
        self._loop = loop
        self._broadcast_cb = broadcast_cb
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            self.client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
            self.client.loop_forever()
        except Exception as exc:
            print(f"[MQTT] Connection error (virtual sim mode still works): {exc}")

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        self.connected = True
        sub_tel = f"{MQTT_TOPIC_PREFIX}/+/telemetry"
        sub_evt = f"{MQTT_TOPIC_PREFIX}/+/event"
        client.subscribe([(sub_tel, 0), (sub_evt, 0)])
        print(f"[MQTT] Connected to {MQTT_BROKER}:{MQTT_PORT} | subscribed to {sub_tel}, {sub_evt}")

    def _on_message(self, client, userdata, msg) -> None:
        try:
            parts = msg.topic.split("/")
            # wattlock/v1/<socket_id>/<kind>
            if len(parts) < 4:
                return
            socket_id = parts[2]
            kind = parts[3]
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception as exc:
            print(f"[MQTT] Bad payload: {exc}")
            return

        if self._loop:
            asyncio.run_coroutine_threadsafe(
                self.handle_device_message(socket_id, kind, payload), self._loop
            )

    async def handle_device_message(self, socket_id: str, kind: str, payload: dict) -> None:
        if kind == "telemetry":
            watts = float(payload.get("watts", 0.0))
            wh = float(payload.get("wh", 0.0))
            sock = db.update_telemetry(socket_id, watts, wh)
            if sock and self._broadcast_cb:
                await self._broadcast_cb({"type": "socket_update", "socket": sock})
            return

        if kind == "event":
            evt = payload.get("event", "")
            wh = payload.get("wh")
            sock = db.get_socket(socket_id)
            if not sock:
                return

            if evt in ("FRAUD_TRIP", "LIMIT_REACHED", "MANUAL_STOP"):
                active = sock.get("active_session")
                if active:
                    final_wh = float(wh) if wh is not None else active["wh_used"]
                    ratio = min(1.0, max(0.0, final_wh / max(1, active["max_wh"])))
                    refund_amt = round(max(0.0, active["amount_paid"] * (1.0 - ratio)), 2)
                    rfnd_id = await issue_pro_rata_refund(
                        active["payment_id"], refund_amt, f"Auto settlement: {evt}"
                    )
                    status_map = {
                        "FRAUD_TRIP": "FRAUD_TRIPPED",
                        "LIMIT_REACHED": "COMPLETED",
                        "MANUAL_STOP": "REFUNDED_EARLY",
                    }
                    msg_text = (
                        f"Wattage-tier overload detected ({payload.get('watts', '?')}W > {active['max_watts']}W). Relay cut in 3s; ₹{refund_amt:.2f} refunded."
                        if evt == "FRAUD_TRIP"
                        else f"Session ended ({evt}). Settled ₹{refund_amt:.2f} refund."
                    )
                    settled = db.settle_session(
                        active["id"],
                        status_map.get(evt, "COMPLETED"),
                        msg_text,
                        refund_id=rfnd_id,
                        final_wh=final_wh,
                    )
                    alert = db.record_alert(socket_id, evt, msg_text)
                    if self._broadcast_cb:
                        await self._broadcast_cb(
                            {
                                "type": "session_settled",
                                "session": settled,
                                "alert": alert,
                                "socket": db.get_socket(socket_id),
                            }
                        )
            elif evt == "TAMPER_ALERT":
                alert = db.record_alert(
                    socket_id,
                    "TAMPER_ALERT",
                    f"Physical tamper detected on {socket_id}! Back-plate switch released.",
                )
                if self._broadcast_cb:
                    await self._broadcast_cb(
                        {
                            "type": "alert",
                            "alert": alert,
                            "socket": db.get_socket(socket_id),
                        }
                    )
            elif evt == "TAMPER_CLEARED":
                alert = db.record_alert(
                    socket_id,
                    "TAMPER_CLEARED",
                    f"Tamper switch restored on {socket_id}.",
                )
                if self._broadcast_cb:
                    await self._broadcast_cb(
                        {
                            "type": "alert",
                            "alert": alert,
                            "socket": db.get_socket(socket_id),
                        }
                    )

    def publish_command(self, socket_id: str, command: dict) -> None:
        if not self.connected:
            return
        topic = f"{MQTT_TOPIC_PREFIX}/{socket_id}/cmd"
        try:
            self.client.publish(topic, json.dumps(command), qos=1)
        except Exception as exc:
            print(f"[MQTT] Publish failed: {exc}")


mqtt_bridge = WattlockMQTTBridge()
