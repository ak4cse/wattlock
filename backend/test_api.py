from fastapi.testclient import TestClient
import main
import database as db


def run_tests():
    db.init_db()
    with TestClient(main.app) as client:
        # 1. Health
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        # 2. Create order + verify UPI + unlock WL-01
        order_res = client.post(
            "/api/payments/create-order",
            json={"socket_id": "WL-01", "tier_id": "tier_phone"},
        )
        assert order_res.status_code == 200
        order_id = order_res.json()["order"]["order_id"]

        verify_res = client.post(
            "/api/payments/verify",
            json={
                "socket_id": "WL-01",
                "tier_id": "tier_phone",
                "order_id": order_id,
            },
        )
        assert verify_res.status_code == 200
        session = verify_res.json()["session"]
        session_id = session["id"]
        token = session["offline_token"]

        # 3. Verify offline HMAC-SHA256 token
        tok_res = client.post("/api/tokens/verify", json={"token": token})
        assert tok_res.status_code == 200
        assert tok_res.json()["valid"] is True
        assert tok_res.json()["parsed"]["socket_id"] == "WL-01"

        # 4. Telemetry update (30 Wh out of 150 Wh = 20% = Rs 2.00 used)
        tel_res = client.post(
            "/api/sockets/WL-01/simulate-telemetry",
            json={"watts": 60.0, "wh": 30.0},
        )
        assert tel_res.status_code == 200
        assert tel_res.json()["current_watts"] == 60.0

        # 5. Early stop & pro-rata refund (Rs 10.00 - Rs 2.00 = Rs 8.00)
        stop_res = client.post(f"/api/sessions/{session_id}/stop")
        assert stop_res.status_code == 200
        settled = stop_res.json()["session"]
        assert settled["status"] == "REFUNDED_EARLY"
        assert settled["amount_refunded"] == 8.0

        # 6. Tamper alert + clear
        t1 = client.post(
            "/api/sockets/WL-01/simulate-telemetry",
            json={"event": "TAMPER_ALERT"},
        )
        assert t1.status_code == 200
        assert t1.json()["tamper_alert"] is True

        t2 = client.post(
            "/api/sockets/WL-01/simulate-telemetry",
            json={"event": "TAMPER_CLEARED"},
        )
        assert t2.status_code == 200
        assert t2.json()["tamper_alert"] is False

        print("ALL WATTLOCK E2E TESTS PASSED!")
        print(f"  Session: {session_id} | Offline Token: {token} | Refund: Rs {settled['amount_refunded']}")


if __name__ == "__main__":
    run_tests()
