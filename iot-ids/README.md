# AI-Powered IoT Network Monitoring and Intrusion Detection (ESP32)

An ESP32 monitors its **own Wi-Fi link** (signal, latency, packet loss, reconnects), sends the metrics to the cloud, and an AI model (Isolation Forest) decides whether the device is behaving normally. The result drives LEDs and a buzzer on the ESP32 (closed loop) and a live dashboard.

| Level | LED | Meaning |
|---|---|---|
| 0 | Green | Network normal |
| 1 | Yellow | Suspicious activity (anomaly in one metric group) |
| 2 | Red + buzzer | Intrusion detected (repeated disconnects or persistent multi-group anomaly) |

> **Scope:** this is **device-level monitoring** of the ESP32's own connection. It is **not** a network-wide IDS. Attacks are simulated on our own isolated network (hotspot or modem): moving the board, congesting the link, switching the access point off and on.

## Architecture

```
ESP32 --MQTT--> ThingsBoard Cloud --REST--> collector.py --> SQLite (data.db)
  ^                    ^                         |                  |
  |                    |                         v                  v
  +-- LEDs/buzzer <-- alert_level (shared attr) -+-- AI model    Streamlit dashboard
                                                   (Isolation Forest)
```

1. The ESP32 publishes JSON telemetry every 5 s to ThingsBoard (MQTT, device access token).
2. `backend/collector.py` polls the ThingsBoard REST API, stores each sample in `data.db`, runs the AI model, and writes `alert_level` (0/1/2) back as a shared attribute.
3. The ESP32 reads `alert_level` and drives the LEDs and buzzer. If the AI is silent for 30 s or Wi-Fi is down, it falls back to a local threshold rule.
4. The Streamlit dashboard reads `data.db` and shows status, metrics, charts and alerts.

## Metrics sent by the ESP32

| Key | Description |
|---|---|
| `rssi`, `rssi_std` | Signal strength and its spread over the last 10 readings |
| `latency_ms` | Average TCP connect time to 1.1.1.1:443 (last 20 probes, one every 2 s) |
| `loss_pct` | Share of failed probes in the last 20 |
| `reconnects_5min` | Wi-Fi disconnect events in the last 5 minutes |
| `last_disc_reason` | Reason code of the last disconnect |
| `mqtt_fail`, `heap_free`, `uptime_s` | Health indicators |

## AI model

- **Isolation Forest**, unsupervised, trained on real "normal" samples collected from our own network (`train_real.py` reads `data.db`, saves `model_real.joblib`).
- Features: `rssi`, `rssi_std`, `latency_ms`, `loss_pct`, `reconnects_5min`, normalized per metric.
- **Hybrid decision:**
  - Yellow: anomaly score below the learned threshold, or a metric far from normal (|z| > 3.5) in one group (signal, latency, connectivity).
  - Red: `reconnects_5min >= 3` (deauthentication-like pattern), or a persistent anomaly (3 consecutive samples) across at least two groups.
- **Limitation:** the model learns the "normal" of the environment it was trained in. Retrain (`python train_real.py`) when the location or network changes.

## Hardware

| Component | ESP32 pin |
|---|---|
| Green LED (+220 ohm) | GPIO 18 |
| Yellow LED (+220 ohm) | GPIO 19 |
| Red LED (+220 ohm) | GPIO 5 |
| Buzzer module, signal S | GPIO 15 (+ to 3V3, - to GND) |

## Project structure

```
iot-ids/
├── esp32_firmware/ids_node/ids_node.ino   # final firmware (closed loop)
├── esp32_firmware/hw_test/hw_test.ino     # LED/buzzer/Wi-Fi scan test
├── backend/collector.py, config.py        # ThingsBoard -> SQLite -> AI -> alert_level
├── ai_model/real_detector.py              # Isolation Forest + decision rules
├── train_real.py                          # trains model_real.joblib from data.db
├── dashboard/app.py                       # Streamlit dashboard (live + simulation)
├── requirements.txt
└── README.md
```

## Setup

1. Install Python 3.10+ and Arduino IDE 2.x with the ESP32 board package and the libraries **PubSubClient** and **ArduinoJson 7.x**.
2. Create a ThingsBoard Cloud account, add a device `esp32_ids_01`, copy its access token and its device ID.
3. In `ids_node.ino`, set `WIFI_SSID`, `WIFI_PASS`, `TB_TOKEN` (2.4 GHz network only), then upload (board: ESP32 Dev Module).
4. Create `backend/config.py`:

```python
TB_URL = "https://eu.thingsboard.cloud"
TB_USER = "your_thingsboard_email"
TB_PASS = "your_thingsboard_password"
DEVICE_ID = "your_device_id"
```

5. Install packages: `python -m pip install -r requirements.txt`

## Run

1. Collect about 10-15 minutes of normal data, with the collector running (first run may show yellow, this is expected before training).
2. Train the model from the project root: `python train_real.py`
3. Terminal 1, in `backend/`: `python collector.py`
4. Terminal 2, in the project root: `python -m streamlit run dashboard/app.py` (open http://localhost:8501, Source: Live ESP32).

## Test results

| Scenario | How it is produced | Observed result |
|---|---|---|
| Normal | Board idle, stable signal | Green, "All metrics within learned normal" |
| Weak signal | Move the board away or cover it | Yellow, "Anomaly in: signal" |
| High latency | Large download on the same network | Yellow, "Anomaly in: latency" |
| Repeated disconnections | Switch the access point off/on 3 times | Red, "Repeated disconnects", LED red + buzzer |

The red state lasts about 5 minutes because `reconnects_5min` uses a sliding 5-minute window. Press EN (reset) on the ESP32 to clear it during a demo.

## Security notes

- Never commit or share `config.py` or `ids_node.ino` with real credentials. Use placeholders (`YOUR_...`) before sharing.
- Change the Wi-Fi and ThingsBoard passwords after the project if they were shared anywhere.

## Future work

- Multi-device support.
- Real deauthentication detection with packet sniffing (monitor mode).
- Email / SMS alerts.
- Continuous or per-environment retraining.