import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from config import DEFAULT_SOCKETS

DB_PATH = Path(__file__).parent / "wattlock.db"
_lock = threading.Lock()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _lock:
        conn = get_conn()
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS sockets (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                location TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'IDLE',
                relay_on INTEGER NOT NULL DEFAULT 0,
                current_watts REAL NOT NULL DEFAULT 0.0,
                session_wh REAL NOT NULL DEFAULT 0.0,
                tamper_alert INTEGER NOT NULL DEFAULT 0,
                active_session_id TEXT,
                last_seen TEXT
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                socket_id TEXT NOT NULL,
                tier_id TEXT NOT NULL,
                tier_name TEXT NOT NULL,
                max_watts INTEGER NOT NULL,
                max_wh INTEGER NOT NULL,
                duration_sec INTEGER NOT NULL,
                amount_paid REAL NOT NULL,
                amount_used REAL NOT NULL DEFAULT 0.0,
                amount_refunded REAL NOT NULL DEFAULT 0.0,
                wh_used REAL NOT NULL DEFAULT 0.0,
                status TEXT NOT NULL,
                payment_mode TEXT NOT NULL,
                payment_id TEXT NOT NULL,
                refund_id TEXT,
                offline_token TEXT NOT NULL,
                end_reason TEXT,
                created_at TEXT NOT NULL,
                ended_at TEXT
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                socket_id TEXT NOT NULL,
                alert_type TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        for sock in DEFAULT_SOCKETS:
            cur.execute(
                """
                INSERT OR IGNORE INTO sockets (id, name, location, status, last_seen)
                VALUES (?, ?, ?, 'IDLE', ?)
                """,
                (sock["id"], sock["name"], sock["location"], utc_now()),
            )
        conn.commit()
        conn.close()


def dict_row(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


def list_sockets() -> list[dict]:
    with _lock:
        conn = get_conn()
        rows = conn.execute("SELECT * FROM sockets ORDER BY id").fetchall()
        result = []
        for r in rows:
            s = dict(r)
            s["relay_on"] = bool(s["relay_on"])
            s["tamper_alert"] = bool(s["tamper_alert"])
            if s["active_session_id"]:
                sess = conn.execute(
                    "SELECT * FROM sessions WHERE id = ?", (s["active_session_id"],)
                ).fetchone()
                s["active_session"] = dict_row(sess)
            else:
                s["active_session"] = None
            result.append(s)
        conn.close()
        return result


def get_socket(socket_id: str) -> dict | None:
    for s in list_sockets():
        if s["id"] == socket_id:
            return s
    return None


def create_session_record(data: dict) -> dict:
    with _lock:
        conn = get_conn()
        conn.execute(
            """
            INSERT INTO sessions (
                id, socket_id, tier_id, tier_name, max_watts, max_wh, duration_sec,
                amount_paid, status, payment_mode, payment_id, offline_token, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?, ?, ?)
            """,
            (
                data["id"],
                data["socket_id"],
                data["tier_id"],
                data["tier_name"],
                data["max_watts"],
                data["max_wh"],
                data["duration_sec"],
                data["amount_paid"],
                data["payment_mode"],
                data["payment_id"],
                data["offline_token"],
                utc_now(),
            ),
        )
        conn.execute(
            """
            UPDATE sockets
            SET status = 'ACTIVE', relay_on = 1, current_watts = 0.0, session_wh = 0.0,
                tamper_alert = 0, active_session_id = ?, last_seen = ?
            WHERE id = ?
            """,
            (data["id"], utc_now(), data["socket_id"]),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (data["id"],)).fetchone()
        conn.close()
        return dict(row)


def update_telemetry(socket_id: str, watts: float, wh: float) -> dict | None:
    with _lock:
        conn = get_conn()
        sock = conn.execute("SELECT * FROM sockets WHERE id = ?", (socket_id,)).fetchone()
        if not sock:
            conn.close()
            return None
        active_id = sock["active_session_id"]
        conn.execute(
            """
            UPDATE sockets
            SET current_watts = ?, session_wh = ?, last_seen = ?
            WHERE id = ?
            """,
            (watts, wh, utc_now(), socket_id),
        )
        if active_id:
            sess = conn.execute("SELECT * FROM sessions WHERE id = ?", (active_id,)).fetchone()
            if sess and sess["status"] == "ACTIVE":
                ratio = min(1.0, max(0.0, wh / max(1, sess["max_wh"])))
                used = round(sess["amount_paid"] * ratio, 2)
                conn.execute(
                    "UPDATE sessions SET wh_used = ?, amount_used = ? WHERE id = ?",
                    (round(wh, 3), used, active_id),
                )
        conn.commit()
        conn.close()
    return get_socket(socket_id)


def settle_session(
    session_id: str,
    new_status: str,
    reason: str,
    refund_id: str | None = None,
    final_wh: float | None = None,
) -> dict | None:
    with _lock:
        conn = get_conn()
        sess = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if not sess:
            conn.close()
            return None
        wh_used = final_wh if final_wh is not None else sess["wh_used"]
        ratio = min(1.0, max(0.0, wh_used / max(1, sess["max_wh"])))
        amount_used = round(sess["amount_paid"] * ratio, 2)
        amount_refunded = round(max(0.0, sess["amount_paid"] - amount_used), 2)

        conn.execute(
            """
            UPDATE sessions
            SET status = ?, wh_used = ?, amount_used = ?, amount_refunded = ?,
                refund_id = ?, end_reason = ?, ended_at = ?
            WHERE id = ?
            """,
            (
                new_status,
                round(wh_used, 3),
                amount_used,
                amount_refunded,
                refund_id,
                reason,
                utc_now(),
                session_id,
            ),
        )
        sock_status = "TRIPPED" if "FRAUD" in new_status else "IDLE"
        conn.execute(
            """
            UPDATE sockets
            SET status = ?, relay_on = 0, current_watts = 0.0, active_session_id = NULL, last_seen = ?
            WHERE id = ?
            """,
            (sock_status, utc_now(), sess["socket_id"]),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        conn.close()
        return dict(updated)


def record_alert(socket_id: str, alert_type: str, message: str) -> dict:
    with _lock:
        conn = get_conn()
        cur = conn.execute(
            "INSERT INTO alerts (socket_id, alert_type, message, created_at) VALUES (?, ?, ?, ?)",
            (socket_id, alert_type, message, utc_now()),
        )
        if alert_type == "TAMPER_ALERT":
            conn.execute(
                "UPDATE sockets SET tamper_alert = 1, last_seen = ? WHERE id = ?",
                (utc_now(), socket_id),
            )
        elif alert_type == "TAMPER_CLEARED":
            conn.execute(
                "UPDATE sockets SET tamper_alert = 0, last_seen = ? WHERE id = ?",
                (utc_now(), socket_id),
            )
        conn.commit()
        row = conn.execute("SELECT * FROM alerts WHERE id = ?", (cur.lastrowid,)).fetchone()
        conn.close()
        return dict(row)


def list_sessions(limit: int = 25) -> list[dict]:
    with _lock:
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM sessions ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]


def list_alerts(limit: int = 25) -> list[dict]:
    with _lock:
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]


def get_session(session_id: str) -> dict | None:
    with _lock:
        conn = get_conn()
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        conn.close()
        return dict_row(row)
