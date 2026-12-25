"""Run the detector on every simulated scenario:  python ai_model/test_scenarios.py"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dashboard"))
from ai_model.detector import Detector  # noqa: E402
from sim import SCENARIOS, generate_sample  # noqa: E402

det = Detector().fit()
print(f"Anomaly threshold: {det.threshold:.3f}\n")
print(f"{'Scenario':36s} {'Normal':>7s} {'Suspicious':>11s} {'Intrusion':>10s}")
for name, sc in SCENARIOS.items():
    rng = np.random.default_rng(1)
    flags, levels = [], []
    for _ in range(60):
        a = det.assess(generate_sample(sc, rng), flags)
        flags = (flags + [a["is_anomaly"]])[-5:]
        levels.append(a["level"])
    print(f"{name:36s} {levels.count(0):7d} {levels.count(1):11d} {levels.count(2):10d}")
