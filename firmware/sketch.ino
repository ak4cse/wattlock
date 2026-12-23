/*
 * WATTLOCK — Pay-Per-Use IoT Power Node (ESP32 + Instant SSD1306 OLED + Wokwi)
 * Author: Ankush Kumar | Baloon National Hackathon 2.0
 */

#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Preferences.h>

// -------- Configuration --------
const char* SOCKET_ID     = "WL-01";
const char* WIFI_SSID     = "Wokwi-GUEST";
const char* WIFI_PASS     = "";
const char* MQTT_BROKER   = "broker.hivemq.com";
const int   MQTT_PORT     = 1883;
const char* HMAC_SECRET   = "wattlock-super-secret-key-2026";

// -------- Pins --------
#define PIN_RELAY       26
#define PIN_LED_ACTIVE  27
#define PIN_LED_TRIP    14
#define PIN_POT_WATTS   34
#define PIN_TAMPER_BTN  33
#define PIN_BUZZER      25

// -------- Display --------
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

WiFiClient espClient;
PubSubClient mqtt(espClient);
Preferences prefs;

// -------- Session State --------
bool sessionActive = false;
String currentSessionId = "";
int maxWatts = 100;
float maxWh = 150.0;
float priceInr = 10.0;
float sessionWh = 0.0;
float currentWatts = 0.0;

unsigned long lastTickMs = 0;
unsigned long lastTelemetryMs = 0;
unsigned long overloadStartMs = 0;
unsigned long tamperHoldUntilMs = 0;
bool tamperTriggered = false;
String usedNonces = "";

String topicCmd = String("wattlock/v1/") + SOCKET_ID + "/cmd";
String topicTel = String("wattlock/v1/") + SOCKET_ID + "/telemetry";
String topicEvt = String("wattlock/v1/") + SOCKET_ID + "/event";

// ============================================================================
// Self-contained RFC-2104 HMAC-SHA256 (64-bit length safe for 32-bit ESP32)
// ============================================================================
static const uint32_t SHA256_K[64] = {
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
  0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
  0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
  0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
  0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
  0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
};

inline uint32_t rotr32(uint32_t x, uint32_t n) { return (x >> n) | (x << (32 - n)); }

void sha256Raw(const uint8_t* data, size_t len, uint8_t out[32]) {
  uint32_t h[8] = {
    0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,
    0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19
  };
  uint64_t totalBits = (uint64_t)len * 8ULL;
  size_t paddedLen = ((len + 9 + 63) / 64) * 64;
  uint8_t* buf = (uint8_t*)calloc(paddedLen, 1);
  memcpy(buf, data, len);
  buf[len] = 0x80;
  for (int i = 0; i < 8; i++) {
    buf[paddedLen - 1 - i] = (uint8_t)((totalBits >> (i * 8)) & 0xFF);
  }
  for (size_t off = 0; off < paddedLen; off += 64) {
    uint32_t w[64];
    for (int i = 0; i < 16; i++) {
      w[i] = ((uint32_t)buf[off + i*4] << 24) | ((uint32_t)buf[off + i*4 + 1] << 16) |
             ((uint32_t)buf[off + i*4 + 2] << 8) | ((uint32_t)buf[off + i*4 + 3]);
    }
    for (int i = 16; i < 64; i++) {
      uint32_t s0 = rotr32(w[i-15], 7) ^ rotr32(w[i-15], 18) ^ (w[i-15] >> 3);
      uint32_t s1 = rotr32(w[i-2], 17) ^ rotr32(w[i-2], 19) ^ (w[i-2] >> 10);
      w[i] = w[i-16] + s0 + w[i-7] + s1;
    }
    uint32_t a=h[0], b=h[1], c=h[2], d=h[3], e=h[4], f=h[5], g=h[6], hh=h[7];
    for (int i = 0; i < 64; i++) {
      uint32_t S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
      uint32_t ch = (e & f) ^ ((~e) & g);
      uint32_t temp1 = hh + S1 + ch + SHA256_K[i] + w[i];
      uint32_t S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
      uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
      uint32_t temp2 = S0 + maj;
      hh = g; g = f; f = e; e = d + temp1;
      d = c; c = b; b = a; a = temp1 + temp2;
    }
    h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=hh;
  }
  free(buf);
  for (int i = 0; i < 8; i++) {
    out[i*4]   = (h[i] >> 24) & 0xFF;
    out[i*4+1] = (h[i] >> 16) & 0xFF;
    out[i*4+2] = (h[i] >> 8) & 0xFF;
    out[i*4+3] = h[i] & 0xFF;
  }
}

String computeHmac8(const String& payload) {
  uint8_t keyBlock[64];
  memset(keyBlock, 0, 64);
  size_t keyLen = strlen(HMAC_SECRET);
  if (keyLen > 64) {
    sha256Raw((const uint8_t*)HMAC_SECRET, keyLen, keyBlock);
  } else {
    memcpy(keyBlock, HMAC_SECRET, keyLen);
  }

  uint8_t oPad[64], iPad[64];
  for (int i = 0; i < 64; i++) {
    iPad[i] = keyBlock[i] ^ 0x36;
    oPad[i] = keyBlock[i] ^ 0x5c;
  }

  size_t msgLen = payload.length();
  uint8_t* innerBuf = (uint8_t*)malloc(64 + msgLen);
  memcpy(innerBuf, iPad, 64);
  memcpy(innerBuf + 64, payload.c_str(), msgLen);
  uint8_t innerHash[32];
  sha256Raw(innerBuf, 64 + msgLen, innerHash);
  free(innerBuf);

  uint8_t outerBuf[96];
  memcpy(outerBuf, oPad, 64);
  memcpy(outerBuf + 64, innerHash, 32);
  uint8_t hmacResult[32];
  sha256Raw(outerBuf, 96, hmacResult);

  String hexStr = "";
  for (int i = 0; i < 4; i++) {
    char buf[3];
    sprintf(buf, "%02X", hmacResult[i]);
    hexStr += buf;
  }
  return hexStr;
}
// ============================================================================

void beep(int ms = 120) {
  digitalWrite(PIN_BUZZER, HIGH);
  delay(ms);
  digitalWrite(PIN_BUZZER, LOW);
}

void setRelay(bool on) {
  digitalWrite(PIN_RELAY, on ? HIGH : LOW);
  digitalWrite(PIN_LED_ACTIVE, on ? HIGH : LOW);
}

void updateOLED(const char* banner) {
  display.clearDisplay();
  display.setTextWrap(false);
  display.setTextColor(SSD1306_WHITE);

  // Header (max 21 chars at size 1)
  display.setTextSize(1);
  display.setCursor(0, 0);
  display.printf("WATTLOCK %s [%s]", SOCKET_ID, WiFi.status() == WL_CONNECTED ? "ON" : "OFF");
  display.drawLine(0, 10, 127, 10, SSD1306_WHITE);

  if (tamperTriggered || millis() < tamperHoldUntilMs) {
    display.setTextSize(2);
    display.setCursor(0, 18);
    display.println("TAMPER!");
    display.setTextSize(1);
    display.setCursor(0, 42);
    display.println("Owner alerted!");
  } else if (sessionActive) {
    float cost = priceInr * min(1.0f, sessionWh / max(1.0f, maxWh));
    display.setTextSize(2);
    display.setCursor(0, 15);
    display.printf("%.0fW / %dW", currentWatts, maxWatts);

    display.setTextSize(1);
    display.setCursor(0, 38);
    display.printf("ENERGY: %.2f/%.0f Wh", sessionWh, maxWh);
    display.setCursor(0, 50);
    display.printf("USED:   Rs %.2f", cost);
  } else {
    display.setTextSize(1);
    display.setCursor(0, 16);
    display.println(banner);
    display.setCursor(0, 32);
    display.println("1. Scan QR to pay");
    display.setCursor(0, 44);
    display.println("2. Or paste WL: token");
  }
  display.display();
}

void publishEvent(const char* eventName, float wattsVal) {
  JsonDocument doc;
  doc["event"] = eventName;
  doc["session_id"] = currentSessionId;
  doc["watts"] = wattsVal;
  doc["wh"] = sessionWh;
  char buf[256];
  serializeJson(doc, buf, sizeof(buf));
  mqtt.publish(topicEvt.c_str(), buf);
  Serial.print("[EVT] ");
  Serial.println(buf);
}

void startSession(String sessId, int tierMaxW, float tierMaxWh, float tierPrice) {
  sessionActive = true;
  currentSessionId = sessId;
  maxWatts = tierMaxW;
  maxWh = tierMaxWh;
  priceInr = tierPrice;
  sessionWh = 0.0;
  overloadStartMs = 0;
  digitalWrite(PIN_LED_TRIP, LOW);
  setRelay(true);

  prefs.begin("wattlock", false);
  prefs.putString("sid", sessId);
  prefs.putFloat("wh", 0.0);
  prefs.end();

  beep(150);
  Serial.printf("[UNLOCK] Session=%s MaxW=%dW MaxWh=%.1f\n", sessId.c_str(), maxWatts, maxWh);
  updateOLED("ACTIVE");
}

void stopSession(const char* reason) {
  if (!sessionActive) return;
  sessionActive = false;
  setRelay(false);
  overloadStartMs = 0;

  prefs.begin("wattlock", false);
  prefs.putFloat("wh", sessionWh);
  prefs.end();

  publishEvent(reason, currentWatts);
  beep(300);
}

// Format: WL:<socket_id>:<max_watts>:<max_wh>:<nonce>:<sig8>
void handleOfflineToken(String token) {
  token.trim();
  if (!token.startsWith("WL:")) return;

  int p1 = token.indexOf(':', 3);
  int p2 = token.indexOf(':', p1 + 1);
  int p3 = token.indexOf(':', p2 + 1);
  int p4 = token.indexOf(':', p3 + 1);
  if (p1 < 0 || p2 < 0 || p3 < 0 || p4 < 0) {
    Serial.println("[OFFLINE] Malformed token");
    return;
  }

  String sock = token.substring(3, p1);
  String maxWS = token.substring(p1 + 1, p2);
  String maxWhS = token.substring(p2 + 1, p3);
  String nonce = token.substring(p3 + 1, p4);
  String sig = token.substring(p4 + 1);
  sig.toUpperCase();

  if (sock != SOCKET_ID) {
    Serial.println("[OFFLINE] Wrong socket ID");
    return;
  }
  if (usedNonces.indexOf(nonce) >= 0) {
    Serial.println("[OFFLINE] Replay rejected: nonce already used");
    return;
  }

  String payload = sock + ":" + maxWS + ":" + maxWhS + ":" + nonce;
  String expected = computeHmac8(payload);
  if (sig == expected) {
    usedNonces += nonce + ",";
    Serial.println("[OFFLINE] HMAC-SHA256 Verified! Unlocking locally.");
    startSession("OFFLINE-" + nonce, maxWS.toInt(), maxWhS.toFloat(), 10.0);
  } else {
    Serial.printf("[OFFLINE] Invalid HMAC! expected=%s got=%s\n", expected.c_str(), sig.c_str());
    digitalWrite(PIN_LED_TRIP, HIGH);
    beep(400);
  }
}

void onMqttMessage(char* topic, byte* payload, unsigned int length) {
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, payload, length);
  if (err) return;

  const char* cmd = doc["cmd"] | "";
  if (strcmp(cmd, "UNLOCK") == 0) {
    String sid = doc["session_id"] | "SES-MQTT";
    int mw = doc["max_watts"] | 100;
    float mwh = doc["max_wh"] | 150.0;
    float pr = doc["price_inr"] | 10.0;
    startSession(sid, mw, mwh, pr);
  } else if (strcmp(cmd, "LOCK") == 0) {
    sessionActive = false;
    setRelay(false);
    Serial.println("[MQTT] Locked by backend.");
    updateOLED("LOCKED - READY");
  }
}

void connectWifiAndMqtt() {
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    int tries = 0;
    while (WiFi.status() != WL_CONNECTED && tries < 20) {
      delay(250);
      tries++;
    }
  }
  if (WiFi.status() == WL_CONNECTED && !mqtt.connected()) {
    String cid = String("wattlock-esp32-") + String(random(1000, 9999));
    if (mqtt.connect(cid.c_str())) {
      mqtt.subscribe(topicCmd.c_str());
      Serial.println("[MQTT] Connected & subscribed.");
    }
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_RELAY, OUTPUT);
  pinMode(PIN_LED_ACTIVE, OUTPUT);
  pinMode(PIN_LED_TRIP, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_TAMPER_BTN, INPUT_PULLUP);
  setRelay(false);

  if (!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("[OLED] Init failed");
  }
  updateOLED("LOCKED - READY");

  mqtt.setServer(MQTT_BROKER, MQTT_PORT);
  mqtt.setCallback(onMqttMessage);
  connectWifiAndMqtt();
  updateOLED("LOCKED - READY");
  lastTickMs = millis();
  lastTelemetryMs = millis();
}

void loop() {
  if (WiFi.status() == WL_CONNECTED) {
    if (!mqtt.connected()) connectWifiAndMqtt();
    mqtt.loop();
  }

  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    handleOfflineToken(line);
  }

  bool btnPressed = (digitalRead(PIN_TAMPER_BTN) == LOW);
  if (btnPressed && !tamperTriggered) {
    tamperTriggered = true;
    tamperHoldUntilMs = millis() + 3000;
    digitalWrite(PIN_LED_TRIP, HIGH);
    publishEvent("TAMPER_ALERT", currentWatts);
    updateOLED("TAMPER!");
    beep(400);
  } else if (!btnPressed && tamperTriggered) {
    tamperTriggered = false;
    digitalWrite(PIN_LED_TRIP, LOW);
    publishEvent("TAMPER_CLEARED", currentWatts);
  }

  unsigned long now = millis();
  int raw = analogRead(PIN_POT_WATTS);
  currentWatts = sessionActive ? (raw / 4095.0f) * 1600.0f : 0.0f;

  if (now - lastTickMs >= 1000) {
    float dtHours = (now - lastTickMs) / 3600000.0f;
    lastTickMs = now;

    if (sessionActive) {
      sessionWh += currentWatts * dtHours * 60.0f;

      if (currentWatts > maxWatts) {
        if (overloadStartMs == 0) overloadStartMs = now;
        if (now - overloadStartMs >= 3000) {
          digitalWrite(PIN_LED_TRIP, HIGH);
          stopSession("FRAUD_TRIP");
          updateOLED("FRAUD TRIP! >LIMIT");
        }
      } else {
        overloadStartMs = 0;
      }

      if (sessionActive && sessionWh >= maxWh) {
        sessionWh = maxWh;
        stopSession("LIMIT_REACHED");
        updateOLED("PACK COMPLETED");
      }
    }
  }

  if (now - lastTelemetryMs >= 1500) {
    lastTelemetryMs = now;
    if (sessionActive) {
      if (mqtt.connected()) {
        JsonDocument doc;
        doc["watts"] = round(currentWatts * 10) / 10.0;
        doc["wh"] = round(sessionWh * 1000) / 1000.0;
        char buf[160];
        serializeJson(doc, buf, sizeof(buf));
        mqtt.publish(topicTel.c_str(), buf);
      }
      updateOLED("ACTIVE");
    }
  }
}
