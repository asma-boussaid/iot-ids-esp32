"""Isolation Forest anomaly detector + intrusion rule (device-level monitoring).

Levels:
  0 = normal              (green)
  1 = anomaly/suspicious  (yellow)  -> Isolation Forest score above threshold
  2 = confirmed intrusion (red)     -> anomaly persists for 3 consecutive windows AND
                                       (2+ metric groups deviate together OR a signature fires)
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

FEATURES = ["rssi", "rssi_std", "latency_ms", "loss_pct", "reconnects_5min"]
GROUPS = {
    "signal": ["rssi", "rssi_std"],
    "latency": ["latency_ms", "loss_pct"],
    "connectivity": ["reconnects_5min"],
}
LABELS = {0: "Normal", 1: "Suspicious", 2: "Intrusion"}
SIGNATURE_RECONNECTS = 4  # repeated forced disconnects (deauth-like pattern)
Z_LIMIT = 6.0             # a metric this many std-devs from normal counts as deviating
STD_FLOOR = {"rssi": 1.0, "rssi_std": 0.5, "latency_ms": 5.0, "loss_pct": 0.5, "reconnects_5min": 0.5}


def make_normal(n=2000, seed=42):
    """Simulated normal behaviour of the device on a healthy 2.4 GHz network."""
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "rssi": rng.normal(-58, 2.5, n),
        "rssi_std": np.abs(rng.normal(1.5, 0.5, n)),
        "latency_ms": np.abs(rng.normal(45, 8, n)),
        "loss_pct": np.clip(rng.exponential(0.3, n), 0, 3),
        "reconnects_5min": rng.choice([0, 0, 0, 0, 1], n).astype(float),
    })


class Detector:
    def __init__(self, seed=42):
        self.seed = seed
        self.model = None

    def fit(self, df=None):
        df = make_normal(seed=self.seed) if df is None else df
        X = df[FEATURES]
        self.mean = X.mean()
        self.std = X.std()
        for f, floor in STD_FLOOR.items():
            self.std[f] = max(self.std[f], floor)
        self.model = IsolationForest(
            n_estimators=200, contamination=0.01, random_state=self.seed
        ).fit(X.values)
        train_scores = -self.model.score_samples(X.values)
        self.threshold = float(np.quantile(train_scores, 0.99))
        return self

    def score(self, row):
        x = np.array([[row[f] for f in FEATURES]], dtype=float)
        return float(-self.model.score_samples(x)[0])

    def assess(self, row, history_flags):
        """row: dict of features. history_flags: list of previous is_anomaly booleans."""
        score = self.score(row)
        z = {f: abs((row[f] - self.mean[f]) / self.std[f]) for f in FEATURES}
        deviating = [g for g, fs in GROUPS.items() if any(z[f] > Z_LIMIT for f in fs)]
        # Hybrid: Isolation Forest score OR a metric far outside the learned range
        # (tree models cannot extrapolate beyond the training range, so the range check covers that).
        is_anom = score > self.threshold or bool(deviating)
        signature = row["reconnects_5min"] >= SIGNATURE_RECONNECTS
        streak = is_anom and len(history_flags) >= 2 and all(history_flags[-2:])

        level = 0
        reason = "Behaviour within the learned normal range"
        if is_anom:
            level = 1
            reason = "Anomaly in: " + (", ".join(deviating) if deviating else "combined metrics")
        if streak and (len(deviating) >= 2 or signature):
            level = 2
            why = "repeated disconnects" if signature else "multiple metric groups"
            reason = f"Persistent anomaly ({why}): " + ", ".join(deviating)
        return {
            "score": score,
            "is_anomaly": bool(is_anom),
            "level": level,
            "label": LABELS[level],
            "deviating": deviating,
            "reason": reason,
        }
