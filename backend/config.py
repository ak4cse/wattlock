import os
from dotenv import load_dotenv

load_dotenv()

WATTLOCK_HMAC_SECRET = os.getenv("WATTLOCK_HMAC_SECRET", "wattlock-super-secret-key-2026")
MQTT_BROKER = os.getenv("MQTT_BROKER", "broker.hivemq.com")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC_PREFIX = os.getenv("MQTT_TOPIC_PREFIX", "wattlock/v1")

RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "").strip()
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*")

# Tariff rate in INR per kWh (1000 Wh) for pro-rata calculation
RATE_PER_KWH_INR = 12.0

TIERS = {
    "tier_phone": {
        "id": "tier_phone",
        "name": "Phone / Gadget",
        "badge": "TIER 1",
        "max_watts": 100,
        "max_wh": 150,
        "duration_sec": 1800,
        "price_inr": 10.0,
        "description": "Mobile, powerbank, earbuds. Trips in 3s if load exceeds 100W.",
        "color": "cyan",
    },
    "tier_laptop": {
        "id": "tier_laptop",
        "name": "Laptop / Workstation",
        "badge": "TIER 2",
        "max_watts": 250,
        "max_wh": 400,
        "duration_sec": 3600,
        "price_inr": 25.0,
        "description": "Laptops, monitors, cameras. Trips in 3s if load exceeds 250W.",
        "color": "lime",
    },
    "tier_erickshaw": {
        "id": "tier_erickshaw",
        "name": "E-Rickshaw / Heavy",
        "badge": "TIER 3",
        "max_watts": 1200,
        "max_wh": 1500,
        "duration_sec": 7200,
        "price_inr": 50.0,
        "description": "E-rickshaw battery top-up & heavy tools. Protected up to 1200W.",
        "color": "orange",
    },
}

DEFAULT_SOCKETS = [
    {
        "id": "WL-01",
        "name": "Hostel Corridor Bay #1",
        "location": "Block A, Ground Floor (Wokwi Live Node)",
    },
    {
        "id": "WL-02",
        "name": "E-Rickshaw Stand #4",
        "location": "Metro Gate 2, North Pillar",
    },
]
