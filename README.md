<div align="center">

# ⚡ WATTLOCK
### **PAY-PER-USE IoT POWER NODE**

*Every socket in India can be a self-service business.*

[![Hackathon](https://img.shields.io/badge/BALOON_HACKATHON_2.0-ROUND_2_PROTOTYPE-C8FF00?style=for-the-badge&labelColor=111111)](https://unstop.com)
[![Wokwi](https://img.shields.io/badge/WOKWI_ESP32-LIVE_SIMULATION-00E5FF?style=for-the-badge&labelColor=111111)](https://wokwi.com/projects/484204572616182785)
[![Stack](https://img.shields.io/badge/FASTAPI_+_REACT_+_MQTT-FF5500?style=for-the-badge&labelColor=111111)](#-technology-stack)

**Individual Entry:** Ankush Kumar • **Track:** Smartify the Physical World

</div>

---

## 🔗 Quick Links

| Resource | Link |
| :--- | :--- |
| **Live Wokwi ESP32 Simulation** | **[wokwi.com/projects/484204572616182785](https://wokwi.com/projects/484204572616182785)** |
| **User PWA & Owner Dashboard** | `https://<your-vercel-app>.vercel.app` *(Deploy in 1 click from `frontend/`)* |
| **Backend API (FastAPI + Swagger)** | `https://<your-render-app>.onrender.com/docs` *(Deploy via `render.yaml`)* |
| **Demo Video** | `<Add YouTube / Google Drive link before Unstop submit>` |

---

## 🎯 Problem & Solution

Shared sockets in **hostels, PGs, co-working spaces, and e-rickshaw charging stands** suffer from unmetered theft (1500W heaters/kettles plugged into phone slots), manual cash collection, and zero refund protection when power cuts out.

**Wattlock** is a 2-minute, zero-rewiring retrofit smart power node that turns any dumb wall socket into a **self-service UPI-metered charging point**:

| Feature | How Wattlock Solves It |
| :--- | :--- |
| **01 • Scan → Pay → Power** | Zero app install. Scan QR on socket → pick wattage tier → pay via UPI/Razorpay Test Mode → relay unlocks automatically. |
| **02 • Offline-First HMAC Token** | Wi-Fi down at the stand? Backend signs an `HMAC-SHA256` token (`WL:WL-01:...`) with anti-replay nonce, verified locally on the ESP32. |
| **03 • Wattage-Tier Fraud Guard** | Paid ₹10 for Phone Charging (`≤100W`) and plugged in a `1500W` heater? ESP32 detects overload and **cuts the relay in 3 seconds**. |
| **04 • Power-Cut Safe Auto-Refund** | NVS/EEPROM checkpoints `Wh` used. Early stop, fraud trip, or grid outage triggers an **instant pro-rata refund**. |
| **05 • Physical Tamper Guard** | Back-plate micro-switch detects prying/unplugging (`#its-india` protection) and fires an instant `TAMPER_ALERT` to the Owner Dashboard. |

---

## 🏗️ System Architecture (Online + Offline Dual Path)

```mermaid
flowchart LR
    U["User PWA (React + QR)"] -->|1. UPI / Razorpay Test| API["FastAPI Backend + SQLite"]
    API -->|2A. Online: MQTT UNLOCK| ESP["ESP32 + Relay + OLED + Sensors"]
    API -.->|2B. Offline: HMAC-SHA256 Token| ESP
    ESP -->|3. Live Watts / Wh / Trips / Tamper| API
    API -->|4. Real-Time WebSockets| OWN["Owner Command Dashboard"]
    API -->|5. Unused Balance| REF["Pro-Rata Auto-Refund Ledger"]
```

---

## 🧰 Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Hardware / Sim** | ESP32 DevKit v1, SSD1306 128×64 OLED, 30A Relay Module, Potentiometer (simulated PZEM-004T), Tamper Pushbutton, Buzzer ([Wokwi Live](https://wokwi.com/projects/484204572616182785)) |
| **Firmware** | Arduino C++, `PubSubClient` (MQTT), `ArduinoJson`, `Adafruit_SSD1306`, self-contained RFC-2104 `HMAC-SHA256`, `Preferences` (NVS) |
| **Backend** | Python FastAPI, Uvicorn, SQLite, `paho-mqtt` (`broker.hivemq.com`), WebSockets (`/ws`), `httpx` |
| **Payments** | Razorpay Test Mode API + built-in zero-key UPI Test Mode Simulator + Pro-Rata Refund Engine |
| **Frontend** | React 18, Vite, Tailwind CSS (neo-brutalist theme), `qrcode.react`, `lucide-react` |

---

## 🚀 Run Locally (₹0 Cost)

### 1. Backend (`backend/`)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
*Optional:* Copy `backend/.env.example` to `backend/.env` and add Razorpay Test keys (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`). If left blank, Wattlock uses its built-in **UPI Test Mode Simulator**.

Run the automated E2E QA suite:
```bash
python test_api.py
```

### 2. Frontend (`frontend/`)
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173**

### 3. Hardware Simulation (Wokwi)
Open **[https://wokwi.com/projects/484204572616182785](https://wokwi.com/projects/484204572616182785)** and click **Start Simulation**:
* **Potentiometer:** Simulates live PZEM-004T load (`0W – 1600W`).
* **Red `TAMPER` Button:** Triggers physical tamper alert + buzzer.
* **Serial Monitor:** Paste any `WL:WL-01:...` Offline HMAC Token from the User PWA to unlock locally without MQTT.

---

## ☁️ 1-Click Free Hosting (Render + Vercel)

1. **Backend (Render):** Import this repo on [render.com](https://render.com) — `render.yaml` is pre-configured (`rootDir: backend`, `uvicorn main:app --host 0.0.0.0 --port $PORT`).
2. **Frontend (Vercel):** Import this repo on [vercel.com](https://vercel.com) with **Root Directory** = `frontend` (`vercel.json` is pre-configured) and set:
   * `VITE_API_URL` = `https://<your-render-service>.onrender.com`
   * `VITE_WS_URL` = `wss://<your-render-service>.onrender.com/ws`

---

## 📋 Hardware Simulation & Open-Source Disclosure
* **Hardware Simulation Disclosure:** Per Baloon National Hackathon 2.0 rules, this Round 2 prototype uses **Wokwi ESP32 Simulation** (with a potentiometer simulating the PZEM-004T AC energy sensor) rather than wiring live 230V AC mains on a breadboard. Production hardware requires optocoupler isolation, a 30A fuse, and a fire-retardant screw-locked enclosure.
* **Open-Source Attribution:** FastAPI, Uvicorn, Paho-MQTT, React, Vite, Tailwind CSS, Lucide Icons, `qrcode.react`, HiveMQ Public MQTT Broker, Adafruit SSD1306/GFX, ArduinoJson, and PubSubClient.
