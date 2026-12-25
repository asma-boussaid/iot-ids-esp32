"""Isolation Forest entraine sur les donnees reelles de l'ESP32 (data.db)."""
import sqlite3
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data.db"
MODEL_PATH = ROOT / "model_real.joblib"

COLS = ["rssi", "rssi_std", "latency_ms", "loss_pct", "reconnects_5min"]
FLOOR = np.array([3.0, 2.0, 30.0, 2.0, 1.0])  # ecart-type minimal par metrique
GROUPS = {"signal": [0, 1], "latency": [2, 3], "connectivity": [4]}
LABELS = {0: "Network normal", 1: "Suspicious activity", 2: "Intrusion detected"}


class RealDetector:
    def __init__(self, model, mean, std, threshold):
        self.model = model
        self.mean = mean
        self.std = std
        self.threshold = threshold

    @classmethod
    def train(cls):
        con = sqlite3.connect(DB_PATH)
        rows = con.execute(f"SELECT {','.join(COLS)} FROM telemetry ORDER BY ts").fetchall()
        con.close()
        X = np.array(rows, dtype=float)
        X = X[~np.isnan(X).any(axis=1)]
        if len(X) < 40:
            raise ValueError(f"Pas assez de donnees ({len(X)} lignes). Il en faut au moins 40.")
        mean = X.mean(axis=0)
        std = np.maximum(X.std(axis=0), FLOOR)
        Z = (X - mean) / std
        model = IsolationForest(n_estimators=200, random_state=42).fit(Z)
        dec = model.decision_function(Z)
        threshold = float(np.percentile(dec, 1) - 0.01)
        print(f"Entraine sur {len(X)} lignes. Seuil = {threshold:.3f}")
        print("Moyennes :", dict(zip(COLS, np.round(mean, 1))))
        return cls(model, mean, std, threshold)

    def save(self):
        joblib.dump({"model": self.model, "mean": self.mean,
                     "std": self.std, "threshold": self.threshold}, MODEL_PATH)

    @classmethod
    def load(cls):
        d = joblib.load(MODEL_PATH)
        return cls(d["model"], d["mean"], d["std"], d["threshold"])

    def assess(self, row, flags):
        x = np.array([[float(row.get(c, 0) or 0) for c in COLS]])
        z = (x - self.mean) / self.std
        score = float(self.model.decision_function(z)[0])
        zmax = np.abs(z[0])
        bad = [g for g, idx in GROUPS.items() if zmax[idx].max() > 3.5]
        is_anom = bool(score < self.threshold or bad)

        persistent = is_anom and len(flags) >= 2 and all(flags[-2:])
        reconnects = float(row.get("reconnects_5min", 0) or 0)

        if reconnects >= 3:
            level, reason = 2, "Repeated disconnects (deauth-like pattern)"
        elif persistent and len(bad) >= 2:
            level, reason = 2, "Persistent anomaly in: " + ", ".join(bad)
        elif is_anom:
            level = 1
            reason = "Anomaly in: " + (", ".join(bad) if bad else "unusual combination")
        else:
            level, reason = 0, "All metrics within learned normal"
        return {"score": score, "is_anomaly": is_anom, "level": level,
                "label": LABELS[level], "reason": reason}