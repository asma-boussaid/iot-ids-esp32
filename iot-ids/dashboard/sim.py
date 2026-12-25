"""Simulated telemetry for testing the dashboard and the AI without hardware."""
from datetime import datetime

SCENARIOS = {
    "Normal operation": "normal",
    "Weak signal (device moved away)": "weak_signal",
    "High latency (congestion)": "high_latency",
    "Frequent disconnections": "disconnects",
    "Unusual connection frequency": "conn_freq",
}


def generate_sample(scenario, rng):
    s = {
        "rssi": rng.normal(-58, 2.5),
        "rssi_std": abs(rng.normal(1.5, 0.5)),
        "latency_ms": abs(rng.normal(45, 8)),
        "loss_pct": min(3.0, rng.exponential(0.3)),
        "reconnects_5min": float(rng.choice([0, 0, 0, 0, 1])),
    }
    if scenario == "weak_signal":
        s["rssi"] = rng.normal(-86, 2.5)
        s["rssi_std"] = abs(rng.normal(4.5, 0.8))
    elif scenario == "high_latency":
        s["latency_ms"] = abs(rng.normal(320, 40))
        s["loss_pct"] = abs(rng.normal(6, 1.5))
    elif scenario == "disconnects":
        s["rssi_std"] = abs(rng.normal(6, 1))
        s["latency_ms"] = abs(rng.normal(160, 30))
        s["loss_pct"] = abs(rng.normal(15, 3))
        s["reconnects_5min"] = float(rng.integers(5, 9))
    elif scenario == "conn_freq":
        s["latency_ms"] = abs(rng.normal(95, 15))
        s["reconnects_5min"] = float(rng.integers(4, 7))
    s["t"] = datetime.now()
    return s
