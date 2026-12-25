// Stage 1: hardware self-test (LEDs, buzzer, Wi-Fi scan)
// Pins: green D18, yellow D19, red D5, buzzer S = D15
#include <WiFi.h>

const int PIN_GREEN  = 18;
const int PIN_YELLOW = 19;
const int PIN_RED    = 5;
const int PIN_BUZZER = 15;

// Set to true if your buzzer module sounds when the pin is LOW
const bool BUZZER_ACTIVE_LOW = false;

void buzzer(bool on) {
  digitalWrite(PIN_BUZZER, (on != BUZZER_ACTIVE_LOW) ? HIGH : LOW);
}

void blinkLed(int pin, const char* name) {
  Serial.print("LED ");
  Serial.println(name);
  for (int i = 0; i < 3; i++) {
    digitalWrite(pin, HIGH); delay(400);
    digitalWrite(pin, LOW);  delay(400);
  }
}

void wifiScan() {
  Serial.println("\nScan Wi-Fi (2.4 GHz)...");
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  int n = WiFi.scanNetworks();
  if (n <= 0) { Serial.println("Aucun reseau trouve"); return; }
  for (int i = 0; i < n; i++) {
    Serial.printf("%2d: %-32s RSSI %d dBm  ch %d\n",
                  i + 1, WiFi.SSID(i).c_str(), WiFi.RSSI(i), WiFi.channel(i));
  }
  WiFi.scanDelete();
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n=== Stage 1: hardware test ===");
  pinMode(PIN_GREEN, OUTPUT);
  pinMode(PIN_YELLOW, OUTPUT);
  pinMode(PIN_RED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  buzzer(false);

  blinkLed(PIN_GREEN, "VERTE (D18)");
  blinkLed(PIN_YELLOW, "JAUNE (D19)");
  blinkLed(PIN_RED, "ROUGE (D5)");

  Serial.println("BUZZER: 3 bips");
  for (int i = 0; i < 3; i++) {
    buzzer(true);  delay(200);
    buzzer(false); delay(300);
  }
  wifiScan();
  Serial.println("\nTest termine.");
}

void loop() {
  delay(10000);
  wifiScan();
}
