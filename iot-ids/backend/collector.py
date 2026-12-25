import os
import sqlite3
import sys
import time

import requests

import config

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
from ai_model.real_detector import RealDetector  # noqa: E402

DB_PATH = os.path.join(ROOT, "data.db")
KEYS = ["rssi", "rssi_std", "latency_ms", "loss_pct", "reconnects_5min",
        "last_disc_reason", "mqtt_fail", "heap_free", "uptime_s"]
POLL_SECONDS = 5

jwt = None
flags = []
LEVEL_ICON = {0: "VERT", 1: "JAUNE", 2: "ROUGE"}


def login():
    global jwt
    r = requests.post(config.TB_URL + "/api/auth/login",
                      json={"username": config.TB_USER, "password": config.TB_PASS},
                      timeout=15)
    r.raise_for_status()
    jwt = r.json()["token"]
    print("Login ThingsBoard OK")


def auth():
    return {"X-Authorization": "Bearer " + jwt}


def fetch_latest():
    url = f"{config.TB_URL}/api/plugins/telemetry/DEVICE/{config.DEVICE_ID}/values/timeseries"
    params = {"keys": ",".join(KEYS), "useStrictDataTypes": "true"}
    r = requests.get(url, params=params, headers=auth(), timeout=15)
    if r.status_code == 401:
        login()
        r = requests.get(url, params=params, headers=auth(), timeout=15)
    r.raise_for_status()
    data = r.json()
    if not data:
        return None
    row = {}
    ts = 0
    for key in KEYS:
        if key in data and data[key]:
            row[key] = data[key][0]["value"]
            ts = max(ts, data[key][0]["ts"])
    row["ts"] = ts
    return row


def push_alert_level(level):
    """Write the shared attribute alert_level on the device (read by the ESP32)."""
    url = (f"{config.TB_URL}/api/plugins/telemetry/DEVICE/"
           f"{config.DEVICE_ID}/attributes/SHARED_SCOPE")
    r = requests.post(url, json={"alert_level": int(level)}, headers=auth(), timeout=15)
    if r.status_code == 401:
        login()
        r = requests.post(url, json={"alert_level": int(level)}, headers=auth(), timeout=15)
    r.raise_for_status()


def init_db():
    con = sqlite3.connect(DB_PATH)
    cols = ", ".join(f"{k} REAL" for k in KEYS)
    con.execute(f"CREATE TABLE IF NOT EXISTS telemetry (ts INTEGER PRIMARY KEY, {cols})")
    con.commit()
    return con


def main():
    global flags
    con = init_db()
    det = RealDetector.load()
    print(f"Modele IA charge (seuil = {det.threshold:.3f})")
    login()
    print("Collecte en cours... (Ctrl+C pour arreter)")
    while True:
        try:
            row = fetch_latest()
            if row and row["ts"]:
                cols = ["ts"] + KEYS
                vals = [row.get(c) for c in cols]
                cur = con.execute(
                    f"INSERT OR IGNORE INTO telemetry ({','.join(cols)}) "
                    f"VALUES ({','.join('?' * len(cols))})", vals)
                con.commit()
                if cur.rowcount:
                    res = det.assess(row, flags)
                    flags = (flags + [res["is_anomaly"]])[-5:]
                    push_alert_level(res["level"])
                    print(f"[{LEVEL_ICON[res['level']]}] score={res['score']:.3f} "
                          f"rssi={row.get('rssi')} lat={row.get('latency_ms')} "
                          f"rec={row.get('reconnects_5min')} -> {res['reason']}")
                else:
                    print("Pas de nouvelle donnee (ESP32 hors ligne ?)")
            else:
                print("Aucune donnee dans ThingsBoard")
        except Exception as e:
            print("Erreur:", e)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()