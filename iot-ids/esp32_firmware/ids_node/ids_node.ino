// Stage 3: real metrics (latency, loss, RSSI stability, reconnects) -> ThingsBoard
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>

// ====== CONFIG: change these three ======
const char* WIFI_SSID = "Molka";
const char* WIFI_PASS = "29042005";
const char* TB_TOKEN  = "d6JvtZhPJ8CaHFHqYCKL";
// ========================================

const char* TB_HOST  = "eu.thingsboard.cloud";
const int   TB_PORT  = 1883;
const char* TB_TOPIC = "v1/devices/me/telemetry";

const int PIN_GREEN  = 18;
const int PIN_YELLOW = 19;
const int PIN_RED    = 5;
const int PIN_BUZZER = 15;
const bool BUZZER_ACTIVE_LOW = false;

const IPAddress PROBE_IP(1, 1, 1, 1);
const uint16_t  PROBE_PORT = 443;
const int PROBE_TIMEOUT_MS = 1500;
const unsigned long PROBE_INTERVAL_MS = 2000;
const unsigned long SEND_INTERVAL_MS  = 5000;

const int WIN = 20;      // last 20 probes
const int RSSI_WIN = 10; // last 10 RSSI readings

WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

bool probeOk[WIN];
int  probeLat[WIN];
int  probeCount = 0, probeIdx = 0;

float rssiBuf[RSSI_WIN];
int   rssiCount = 0, rssiIdx = 0;
int   lastRssi = -100;

volatile unsigned long discTimes[16];
volatile int discIdx = 0, discTotal = 0, lastReason = 0;

// AI closed loop
volatile int aiLevel = -1;            // -1 = nothing received yet
volatile unsigned long lastAiMs = 0;
const unsigned long AI_TIMEOUT_MS = 30000;

int mqttFail = 0;
unsigned long lastProbe = 0, lastSend = 0, lastMqttTry = 0, lastWifiTry = 0;

void onWifiEvent(WiFiEvent_t event, WiFiEventInfo_t info) {
  if (event == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
    discTimes[discIdx] = millis();
    discIdx = (discIdx + 1) % 16;
    if (discTotal < 16) discTotal++;
    lastReason = info.wifi_sta_disconnected.reason;
  }
}

void buzzer(bool on) {
  digitalWrite(PIN_BUZZER, (on != BUZZER_ACTIVE_LOW) ? HIGH : LOW);
}

void setLeds(bool g, bool y, bool r) {
  digitalWrite(PIN_GREEN, g ? HIGH : LOW);
  digitalWrite(PIN_YELLOW, y ? HIGH : LOW);
  digitalWrite(PIN_RED, r ? HIGH : LOW);
}

void connectWifi() {
  Serial.printf("Connexion Wi-Fi a %s ", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  unsigned long start = millis();
  bool blink = false;
  while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) {
    blink = !blink;
    setLeds(false, blink, false);
    Serial.print(".");
    delay(500);
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("\nWi-Fi OK. IP: %s  RSSI: %d dBm\n",
                  WiFi.localIP().toString().c_str(), WiFi.RSSI());
  } else {
    Serial.println("\nWi-Fi pas encore connecte (nouvelle tentative automatique)");
  }
}

void doProbe() {
  bool ok = false;
  int lat = PROBE_TIMEOUT_MS;
  if (WiFi.status() == WL_CONNECTED) {
    WiFiClient c;
    unsigned long t0 = millis();
    ok = c.connect(PROBE_IP, PROBE_PORT, PROBE_TIMEOUT_MS);
    if (ok) lat = (int)(millis() - t0);
    c.stop();
    lastRssi = WiFi.RSSI();
    rssiBuf[rssiIdx] = lastRssi;
    rssiIdx = (rssiIdx + 1) % RSSI_WIN;
    if (rssiCount < RSSI_WIN) rssiCount++;
  }
  probeOk[probeIdx] = ok;
  probeLat[probeIdx] = lat;
  probeIdx = (probeIdx + 1) % WIN;
  if (probeCount < WIN) probeCount++;
}

float avgLatency() {
  long sum = 0;
  int n = 0;
  for (int i = 0; i < probeCount; i++) {
    if (probeOk[i]) { sum += probeLat[i]; n++; }
  }
  return n ? (float)sum / n : (float)PROBE_TIMEOUT_MS;
}

float lossPct() {
  if (probeCount == 0) return 0;
  int fails = 0;
  for (int i = 0; i < probeCount; i++) if (!probeOk[i]) fails++;
  return 100.0f * fails / probeCount;
}

float rssiStd() {
  if (rssiCount < 2) return 0;
  float mean = 0;
  for (int i = 0; i < rssiCount; i++) mean += rssiBuf[i];
  mean /= rssiCount;
  float var = 0;
  for (int i = 0; i < rssiCount; i++) var += (rssiBuf[i] - mean) * (rssiBuf[i] - mean);
  return sqrtf(var / rssiCount);
}

int reconnects5min() {
  int c = 0;
  unsigned long now = millis();
  int total = discTotal;
  for (int i = 0; i < total; i++) {
    if (now - discTimes[i] <= 300000UL) c++;
  }
  return c;
}

// Local fallback rule (used only when the AI is unreachable)
int localLevel(bool wifiUp, float lat, float loss, int rssi, int rec) {
  if (!wifiUp || rec >= 3 || loss >= 30) return 2;
  if (lat > 300 || loss >= 5 || rssi < -80) return 1;
  return 0;
}

// Receives alert_level written by the Python collector (shared attribute)
void onMqttMessage(char* topic, byte* payload, unsigned int len) {
  JsonDocument d;
  if (deserializeJson(d, payload, len)) return;
  JsonVariant v = d["shared"]["alert_level"];
  if (v.isNull()) v = d["alert_level"];
  if (!v.isNull()) {
    int lvl = v.as<int>();
    if (lvl != aiLevel) Serial.printf("IA alert_level = %d\n", lvl);
    aiLevel = lvl;
    lastAiMs = millis();
  }
}

bool connectMqtt() {
  Serial.print("Connexion MQTT a ThingsBoard... ");
  if (mqtt.connect("esp32_ids_01", TB_TOKEN, NULL)) {
    Serial.println("OK");
    mqtt.subscribe("v1/devices/me/attributes");
    mqtt.subscribe("v1/devices/me/attributes/response/+");
    return true;
  }
  mqttFail++;
  Serial.printf("ECHEC, code = %d\n", mqtt.state());
  return false;
}

void reportAndPublish() {
  bool wifiUp = (WiFi.status() == WL_CONNECTED);
  float lat = avgLatency();
  float loss = lossPct();
  float std = rssiStd();
  int rssi = wifiUp ? WiFi.RSSI() : -100;
  int rec = reconnects5min();

  int level = localLevel(wifiUp, lat, loss, rssi, rec);
  bool aiFresh = (aiLevel >= 0) && (millis() - lastAiMs < AI_TIMEOUT_MS);
  if (aiFresh && wifiUp) level = aiLevel;     // the AI decides
  if (wifiUp && !mqtt.connected() && level < 1) level = 1;
  setLeds(level == 0, level == 1, level == 2);

  JsonDocument doc;
  doc["rssi"] = rssi;
  doc["rssi_std"] = roundf(std * 10) / 10.0f;
  doc["latency_ms"] = (int)lat;
  doc["loss_pct"] = roundf(loss * 10) / 10.0f;
  doc["reconnects_5min"] = rec;
  doc["last_disc_reason"] = (int)lastReason;
  doc["mqtt_fail"] = mqttFail;
  doc["heap_free"] = ESP.getFreeHeap();
  doc["uptime_s"] = millis() / 1000;

  char payload[320];
  size_t n = serializeJson(doc, payload, sizeof(payload));

  if (mqtt.connected()) {
    bool ok = mqtt.publish(TB_TOPIC, (const uint8_t*)payload, n, false);
    if (!ok) mqttFail++;
    // ask the current alert_level every cycle (ThingsBoard only pushes on change)
    mqtt.publish("v1/devices/me/attributes/request/1", "{\"sharedKeys\":\"alert_level\"}");
    Serial.printf("[L%d %s] %s -> %s\n", level, aiFresh ? "IA" : "local",
                  payload, ok ? "OK" : "ECHEC");
  } else {
    Serial.printf("[L%d local] %s -> hors ligne (MQTT)\n", level, payload);
  }

  if (level == 2) {
    buzzer(true);
    delay(150);
    buzzer(false);
  }
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n=== IDS ESP32: telemetrie + IA closed loop ===");
  pinMode(PIN_GREEN, OUTPUT);
  pinMode(PIN_YELLOW, OUTPUT);
  pinMode(PIN_RED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  buzzer(false);
  setLeds(false, false, false);

  mqtt.setServer(TB_HOST, TB_PORT);
  mqtt.setKeepAlive(30);
  mqtt.setBufferSize(512);
  mqtt.setCallback(onMqttMessage);

  WiFi.onEvent(onWifiEvent);
  connectWifi();
}

void loop() {
  unsigned long now = millis();

  if (WiFi.status() != WL_CONNECTED && now - lastWifiTry > 8000) {
    lastWifiTry = now;
    Serial.println("Wi-Fi perdu, reconnexion...");
    WiFi.reconnect();
  }

  if (WiFi.status() == WL_CONNECTED && !mqtt.connected() && now - lastMqttTry > 5000) {
    lastMqttTry = now;
    connectMqtt();
  }

  if (mqtt.connected()) mqtt.loop();

  if (now - lastProbe >= PROBE_INTERVAL_MS) {
    lastProbe = now;
    doProbe();
  }

  if (now - lastSend >= SEND_INTERVAL_MS) {
    lastSend = now;
    reportAndPublish();
  }
}