<div align="center">

# WATTLOCK
### **PAY-PER-USE IoT POWER NODE**

*Every socket in India can be a self-service business.*

[![Hackathon](https://img.shields.io/badge/BALOON_HACKATHON_2.0-ROUND_2_PROTOTYPE-C8FF00?style=for-the-badge&labelColor=111111)](https://unstop.com)
[![Wokwi](https://img.shields.io/badge/WOKWI_ESP32-LIVE_SIMULATION-00E5FF?style=for-the-badge&labelColor=111111)](https://wokwi.com/projects/484204572616182785)
[![Stack](https://img.shields.io/badge/FASTAPI_+_REACT_+_MQTT-FF5500?style=for-the-badge&labelColor=111111)](#-technology-stack)

**Author:** Ankush Kumar • **Track:** Smartify the Physical World (Individual Entry)

</div>

---

## Links

| Resource | URL |
| :--- | :--- |
| **Wokwi ESP32 Simulation** | [wokwi.com/projects/484204572616182785](https://wokwi.com/projects/484204572616182785) |
| **User PWA & Owner Dashboard** | `https://<your-vercel-app>.vercel.app` *(Deploy from `frontend/`)* |
| **Backend API (FastAPI + Docs)** | `https://<your-render-app>.onrender.com/docs` *(Deploy via `render.yaml`)* |
| **Demo Video** | `<Add YouTube / Google Drive link>` |

---

## Problem & Solution

Shared electrical sockets in hostels, PGs, co-working spaces, and e-rickshaw charging stands suffer from unmetered theft (e.g., 1500W heaters plugged into common outlets), manual cash collection, and zero refund protection during power outages.

**Wattlock** is a zero-rewiring retrofit smart power node that converts any standard wall socket into a self-service, UPI-metered outlet:

| Capability | Implementation |
| :--- | :--- |
| **01 / Scan, Pay, Unlock** | Zero app installation. Scan the node QR code, select a wattage tier, pay via UPI / Razorpay Test Mode, and unlock the relay. |
| **02 / Offline-First HMAC Token** | When Wi-Fi is unavailable, the backend issues an `HMAC-SHA256` token (`WL:WL-01:...`) with an anti-replay nonce, verified locally on the ESP32. |
| **03 / Wattage-Tier Fraud Guard** | If a user pays for Phone Charging (`<= 100W`) and connects a high-draw appliance, the ESP32 trips the relay in 3 seconds. |
| **04 / Power-Cut Safe Auto-Refund** | Energy consumption (`Wh`) is checkpointed to NVS/EEPROM. Early stops, fraud trips, or grid outages trigger an automatic pro-rata refund. |
| **05 / Physical Tamper Guard** | A back-plate micro-switch detects physical prying/unplugging and dispatches an immediate `TAMPER_ALERT` to the Owner Dashboard. |

---

## System Architecture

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

## Technology Stack

| Layer | Components |
| :--- | :--- |
| **Hardware / Sim** | ESP32 DevKit v1, SSD1306 128x64 OLED, 30A Relay Module, Potentiometer (simulated PZEM-004T), Tamper Pushbutton, Buzzer ([Wokwi](https://wokwi.com/projects/484204572616182785)) |
| **Firmware** | Arduino C++, `PubSubClient`, `ArduinoJson`, `Adafruit_SSD1306`, RFC-2104 `HMAC-SHA256`, `Preferences` (NVS) |
| **Backend** | Python FastAPI, Uvicorn, SQLite, `paho-mqtt` (`broker.hivemq.com`), WebSockets (`/ws`), `httpx` |
| **Payments** | Razorpay Test Mode API with built-in UPI Test Mode Simulator fallback and Pro-Rata Refund Ledger |
| **Frontend** | React 18, Vite, Tailwind CSS, `qrcode.react`, `lucide-react` |

---

## Local Setup

### 1. Backend (`backend/`)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
Optional: copy `backend/.env.example` to `backend/.env` and set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` for Razorpay Test Mode. When unset, the backend uses the built-in UPI Test Mode Simulator.

Run the end-to-end API test suite:
```bash
python test_api.py
```

### 2. Frontend (`frontend/`)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Hardware Simulation (Wokwi)
Open [wokwi.com/projects/484204572616182785](https://wokwi.com/projects/484204572616182785) and start the simulation:
* **Potentiometer:** Simulates live PZEM-004T load (`0W - 1600W`).
* **Red `TAMPER` Button:** Triggers physical tamper alert and buzzer.
* **Serial Monitor:** Paste any `WL:WL-01:...` Offline HMAC Token from the User PWA to unlock locally without MQTT.

---

## Deployment (Free Tier)

1. **Backend (Render):** Create a **Web Service** (Free plan) or Blueprint (`render.yaml`, configured with `plan: free`, `rootDir: backend`, `uvicorn main:app --host 0.0.0.0 --port $PORT`).
2. **Frontend (Vercel):** Import the repository on Vercel with **Root Directory** = `frontend` (`vercel.json` included) and set:
   * `VITE_API_URL` = `https://<your-render-service>.onrender.com`
   * `VITE_WS_URL` = `wss://<your-render-service>.onrender.com/ws`

---

## Hardware Simulation & Open-Source Disclosure
* **Hardware Simulation Disclosure:** Per hackathon guidelines, this Round 2 prototype uses **Wokwi ESP32 Simulation** (with a potentiometer simulating the PZEM-004T AC energy sensor) rather than wiring live 230V AC mains on a breadboard. Production deployment requires optocoupler isolation, a 30A fuse, and a fire-retardant screw-locked enclosure.
* **Open-Source Attribution:** FastAPI, Uvicorn, Paho-MQTT, React, Vite, Tailwind CSS, Lucide Icons, `qrcode.react`, HiveMQ Public MQTT Broker, Adafruit SSD1306/GFX, ArduinoJson, and PubSubClient.
