"""Streamlit app: animated welcome page -> live dashboard (glass / electric-blue theme).
Includes "Connection lost / restored" detection when the device stops sending data.
Run from the project root:  python -m streamlit run dashboard/app.py"""
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ai_model.detector import Detector  # noqa: E402
from ai_model.real_detector import RealDetector, MODEL_PATH  # noqa: E402
from sim import SCENARIOS, generate_sample  # noqa: E402

DB_PATH = ROOT / "data.db"
OFFLINE_AFTER_S = 15  # seconds without new data = connection lost

# ---- edit these for the welcome page ----
TEAM = "Name 1 · Name 2 · Name 3"
SUPERVISOR = "Supervisor: Name"
UNIVERSITY = "University name · 2026"
# -----------------------------------------

COLORS = {0: "#2ecc71", 1: "#f5b82e", 2: "#ff4d4d"}
ICONS = {0: "🟢", 1: "🟡", 2: "🔴"}
TEXT = {0: "Network normal", 1: "Suspicious activity", 2: "Intrusion detected"}

st.set_page_config(page_title="IoT Network IDS", page_icon="🛡️", layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@300;400;600;800&display=swap');
html, body, [class*="css"], .stApp { font-family: 'Manrope', 'Segoe UI', sans-serif; }

.stApp {
  background:
    radial-gradient(1100px 600px at 88% -10%, rgba(45,120,255,.55), transparent 60%),
    radial-gradient(900px 520px at -10% 45%, rgba(20,70,200,.35), transparent 60%),
    linear-gradient(180deg, #040a1c 0%, #07122e 55%, #0a1a45 100%);
  color: #e8f0ff;
}
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2rem; max-width: 1500px; }

section[data-testid="stSidebar"] {
  background: rgba(6, 14, 38, .88);
  border-right: 1px solid rgba(90,150,255,.25);
}

h1 { font-weight: 300 !important; letter-spacing: -0.5px; color: #ffffff; }
h2, h3 { font-weight: 400 !important; color: #dbe8ff; }
[data-testid="stCaptionContainer"] { color: #8fa8d6; }

[data-testid="stMetric"] {
  background: rgba(255,255,255,.045);
  border: 1px solid rgba(90,160,255,.38);
  border-radius: 16px;
  padding: 14px 18px;
  box-shadow: 0 0 26px rgba(40,110,255,.16), inset 0 0 18px rgba(80,150,255,.06);
  backdrop-filter: blur(10px);
}
[data-testid="stMetricLabel"] p {
  text-transform: uppercase; font-size: 12px; letter-spacing: 1.2px; color: #8fb4ff; opacity: .9;
}
[data-testid="stMetricValue"] { font-weight: 300; color: #ffffff; }

[data-testid="stPlotlyChart"] {
  background: rgba(255,255,255,.035);
  border: 1px solid rgba(90,160,255,.30);
  border-radius: 16px;
  padding: 6px;
  box-shadow: 0 0 24px rgba(40,110,255,.12);
}

[data-testid="stDataFrame"] {
  border: 1px solid rgba(90,160,255,.30);
  border-radius: 14px;
  overflow: hidden;
}

.glass {
  background: rgba(255,255,255,.045);
  border: 1px solid rgba(90,160,255,.38);
  border-radius: 16px;
  padding: 16px 18px;
  box-shadow: 0 0 26px rgba(40,110,255,.16);
  backdrop-filter: blur(10px);
  margin-bottom: 14px;
}
.glass .lbl { text-transform: uppercase; font-size: 11px; letter-spacing: 1.2px; color: #8fb4ff; }
.glass .val { font-size: 15px; color: #fff; margin-top: 2px; }
.led { display:inline-block; width:34px; height:34px; border-radius:50%; margin-right:12px; }

.stButton button {
  background: rgba(255,255,255,.06); color: #e8f0ff;
  border: 1px solid rgba(90,160,255,.45); border-radius: 12px;
}
.stButton button:hover { border-color: #6ea8ff; color: #fff; }

/* ===== ANIMATIONS ===== */
.stApp {
  background-size: 140% 140%, 140% 140%, 100% 100%;
  animation: bgDrift 18s ease-in-out infinite alternate;
}
@keyframes bgDrift {
  0%   { background-position: 0% 0%, 0% 0%, 0 0; }
  100% { background-position: 12% 8%, 8% 14%, 0 0; }
}
.stApp::before, .stApp::after {
  content: ""; position: fixed; border-radius: 50%;
  filter: blur(70px); pointer-events: none; z-index: 0;
}
.stApp::before {
  width: 420px; height: 420px; right: -80px; top: -60px;
  background: radial-gradient(circle, rgba(60,140,255,.55), transparent 70%);
  animation: orbA 14s ease-in-out infinite alternate;
}
.stApp::after {
  width: 360px; height: 360px; left: -90px; bottom: -80px;
  background: radial-gradient(circle, rgba(30,90,230,.45), transparent 70%);
  animation: orbB 17s ease-in-out infinite alternate;
}
@keyframes orbA { 0% { transform: translate(0,0) scale(1); } 100% { transform: translate(-90px,70px) scale(1.25); } }
@keyframes orbB { 0% { transform: translate(0,0) scale(1); } 100% { transform: translate(110px,-80px) scale(1.2); } }
.block-container, section[data-testid="stSidebar"] { position: relative; z-index: 1; }

[data-testid="stMetric"], [data-testid="stPlotlyChart"], .glass {
  transition: transform .25s ease, box-shadow .25s ease, border-color .25s ease;
}
[data-testid="stMetric"]:hover, [data-testid="stPlotlyChart"]:hover, .glass:hover {
  transform: translateY(-4px);
  border-color: rgba(130,190,255,.8);
  box-shadow: 0 0 36px rgba(60,140,255,.38);
}
[data-testid="stMetric"] { position: relative; overflow: hidden; }
[data-testid="stMetric"]::after {
  content: ""; position: absolute; top: 0; left: -60%; width: 40%; height: 100%;
  background: linear-gradient(100deg, transparent, rgba(140,190,255,.14), transparent);
  animation: sweep 6s ease-in-out infinite;
}
@keyframes sweep { 0% { left: -60%; } 60%, 100% { left: 130%; } }

.status-banner { animation: bannerPulse 2s ease-in-out infinite; }
@keyframes bannerPulse { 0%, 100% { box-shadow: 0 0 22px var(--c); } 50% { box-shadow: 0 0 44px var(--c); } }
.led.on { animation: ledPulse 2s ease-in-out infinite; }
@keyframes ledPulse {
  0%, 100% { transform: scale(1); filter: brightness(1); }
  50% { transform: scale(1.12); filter: brightness(1.35); }
}
</style>
"""

WELCOME_CSS = """
<style>
section[data-testid="stSidebar"], [data-testid="collapsedControl"], [data-testid="stSidebarCollapsedControl"] { display: none !important; }
.block-container { max-width: 1200px; padding-top: 3.2rem; }

.w-badge {
  display: inline-block; padding: 7px 16px; border-radius: 999px;
  border: 1px solid rgba(110,170,255,.55); background: rgba(60,130,255,.10);
  color: #9fc4ff; font-size: 12px; letter-spacing: 2px; text-transform: uppercase;
  animation: fadeUp .9s ease both;
}
.w-title {
  font-size: clamp(38px, 6vw, 76px); line-height: 1.04; font-weight: 300;
  letter-spacing: -2px; margin: 22px 0 6px 0; color: #fff;
  animation: fadeUp 1s .15s ease both;
}
.w-title b {
  font-weight: 800;
  background: linear-gradient(90deg, #6ea8ff, #7ff0ff, #6ea8ff, #a9c8ff);
  background-size: 300% 100%;
  -webkit-background-clip: text; background-clip: text; color: transparent;
  animation: shimmer 6s linear infinite;
}
.w-sub {
  max-width: 760px; font-size: 18px; font-weight: 300; line-height: 1.6; color: #b9cdf2;
  animation: fadeUp 1s .35s ease both;
}
.w-meta { margin-top: 18px; color: #8fb4ff; font-size: 14px; letter-spacing: .5px; animation: fadeUp 1s .5s ease both; }
.w-meta span { color: #dbe8ff; }

.w-flow {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 6px;
  margin: 46px 0 30px 0; padding: 22px 20px; border-radius: 20px;
  background: rgba(255,255,255,.04); border: 1px solid rgba(90,160,255,.35);
  box-shadow: 0 0 40px rgba(40,110,255,.18); backdrop-filter: blur(12px);
  animation: fadeUp 1s .6s ease both;
}
.w-node {
  text-align: center; padding: 12px 14px; min-width: 110px; border-radius: 14px;
  border: 1px solid rgba(110,170,255,.45); background: rgba(60,130,255,.08);
  color: #e8f0ff; font-size: 14px; font-weight: 600;
  animation: floaty 4s ease-in-out infinite;
}
.w-node small { display: block; font-weight: 300; font-size: 11px; color: #8fb4ff; letter-spacing: 1px; margin-top: 2px; }
.w-node:nth-child(3)  { animation-delay: .4s; }
.w-node:nth-child(5)  { animation-delay: .8s; }
.w-node:nth-child(7)  { animation-delay: 1.2s; }
.w-node:nth-child(9)  { animation-delay: 1.6s; }
.w-arrow {
  flex: 1; min-width: 28px; height: 3px; border-radius: 3px;
  background: linear-gradient(90deg, transparent, #6ea8ff, #7ff0ff, transparent);
  background-size: 220% 100%; animation: flow 2.2s linear infinite;
}

.w-cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 34px; }
@media (max-width: 900px) { .w-cards { grid-template-columns: repeat(2, 1fr); } }
.w-card {
  padding: 22px 20px; border-radius: 18px; background: rgba(255,255,255,.045);
  border: 1px solid rgba(90,160,255,.38); box-shadow: 0 0 26px rgba(40,110,255,.16);
  backdrop-filter: blur(10px); transition: transform .3s ease, box-shadow .3s ease, border-color .3s ease;
  animation: fadeUp 1s ease both;
}
.w-card:nth-child(1) { animation-delay: .75s; } .w-card:nth-child(2) { animation-delay: .9s; }
.w-card:nth-child(3) { animation-delay: 1.05s; } .w-card:nth-child(4) { animation-delay: 1.2s; }
.w-card:hover { transform: translateY(-6px); border-color: rgba(130,190,255,.85); box-shadow: 0 0 42px rgba(60,140,255,.42); }
.w-card .ic { font-size: 26px; }
.w-card h4 { margin: 10px 0 6px 0; font-weight: 600; font-size: 16px; color: #fff; }
.w-card p { margin: 0; font-size: 13px; line-height: 1.5; color: #a9c3f5; font-weight: 300; }

.w-lights { display: flex; align-items: center; gap: 14px; margin: 4px 0 28px 0; animation: fadeUp 1s 1.3s ease both; color: #b9cdf2; font-size: 14px; flex-wrap: wrap; }
.w-dot { width: 16px; height: 16px; border-radius: 50%; display: inline-block; margin-right: 6px; vertical-align: middle; }
.w-dot.g { background: #2ecc71; box-shadow: 0 0 14px #2ecc71; animation: dotPulse 2.4s ease-in-out infinite; }
.w-dot.y { background: #f5b82e; box-shadow: 0 0 14px #f5b82e; animation: dotPulse 2.4s .8s ease-in-out infinite; }
.w-dot.r { background: #ff4d4d; box-shadow: 0 0 14px #ff4d4d; animation: dotPulse 2.4s 1.6s ease-in-out infinite; }

.w-note { margin-top: 26px; color: #7f98c8; font-size: 12px; animation: fadeUp 1s 1.5s ease both; }

div.stButton > button[kind="primary"] {
  background: linear-gradient(90deg, #2f6bff, #38b6ff); color: #fff; border: none;
  border-radius: 14px; padding: 14px 34px; font-size: 17px; font-weight: 600; letter-spacing: .3px;
  box-shadow: 0 0 34px rgba(60,140,255,.55); transition: transform .2s ease, box-shadow .2s ease;
  animation: btnGlow 2.6s ease-in-out infinite;
}
div.stButton > button[kind="primary"]:hover { transform: translateY(-3px) scale(1.03); box-shadow: 0 0 52px rgba(80,170,255,.8); color: #fff; }

@keyframes fadeUp { from { opacity: 0; transform: translateY(26px); } to { opacity: 1; transform: translateY(0); } }
@keyframes shimmer { 0% { background-position: 0% 50%; } 100% { background-position: 300% 50%; } }
@keyframes floaty { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-7px); } }
@keyframes flow { 0% { background-position: 220% 0; } 100% { background-position: -120% 0; } }
@keyframes dotPulse { 0%, 100% { transform: scale(1); opacity: .75; } 50% { transform: scale(1.35); opacity: 1; } }
@keyframes btnGlow { 0%, 100% { box-shadow: 0 0 26px rgba(60,140,255,.45); } 50% { box-shadow: 0 0 48px rgba(80,170,255,.8); } }
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)


@st.cache_resource
def load_sim_detector():
    return Detector().fit()


@st.cache_resource
def load_real_detector(mtime):
    return RealDetector.load()


det = load_sim_detector()
ss = st.session_state
if "page" not in ss:
    ss.page = "welcome"
if "hist" not in ss:
    ss.hist, ss.flags, ss.alerts = [], [], []
    ss.rng = np.random.default_rng(7)
    ss.last_level = 0
    ss.running = True
    ss.start = datetime.now()
    ss.last_ts = 0
    ss.prev_source = None
    ss.offline_since = None


# ======================= WELCOME PAGE =======================
def welcome_page():
    st.markdown(WELCOME_CSS, unsafe_allow_html=True)
    st.markdown(
        "<div class='w-badge'>Final Year Project · IoT Security</div>"
        "<div class='w-title'>AI-Powered <b>IoT Network</b><br>Monitoring &amp; Intrusion Detection</div>"
        "<div class='w-sub'>An ESP32 watches its own Wi-Fi link in real time. "
        "An Isolation Forest model flags anomalies and confirmed intrusions, "
        "and the result drives LEDs, a buzzer and this live dashboard.</div>"
        f"<div class='w-meta'><span>{TEAM}</span> &nbsp;|&nbsp; {SUPERVISOR} &nbsp;|&nbsp; {UNIVERSITY}</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        "<div class='w-flow'>"
        "<div class='w-node'>ESP32<small>SENSOR</small></div><div class='w-arrow'></div>"
        "<div class='w-node'>ThingsBoard<small>CLOUD</small></div><div class='w-arrow'></div>"
        "<div class='w-node'>Collector<small>PYTHON</small></div><div class='w-arrow'></div>"
        "<div class='w-node'>AI Model<small>ISOLATION FOREST</small></div><div class='w-arrow'></div>"
        "<div class='w-node'>LEDs + Buzzer<small>CLOSED LOOP</small></div>"
        "</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        "<div class='w-cards'>"
        "<div class='w-card'><div class='ic'>📡</div><h4>Real-time metrics</h4>"
        "<p>RSSI, latency, packet loss and reconnects measured on the device every 5 s.</p></div>"
        "<div class='w-card'><div class='ic'>🧠</div><h4>Unsupervised AI</h4>"
        "<p>Isolation Forest learns normal behavior. No labeled attack data needed.</p></div>"
        "<div class='w-card'><div class='ic'>🔁</div><h4>Closed loop</h4>"
        "<p>The AI decision returns to the ESP32 and drives its LEDs and buzzer.</p></div>"
        "<div class='w-card'><div class='ic'>📊</div><h4>Live dashboard</h4>"
        "<p>Status banner, charts and a security alerts log, updated every 2 s.</p></div>"
        "</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        "<div class='w-lights'>"
        "<span><span class='w-dot g'></span>Normal</span>"
        "<span><span class='w-dot y'></span>Suspicious activity</span>"
        "<span><span class='w-dot r'></span>Intrusion detected</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    if st.button("Launch dashboard  →", type="primary"):
        ss.page = "dashboard"
        st.rerun()

    st.markdown(
        "<div class='w-note'>Device-level monitoring of an ESP32's own Wi-Fi link. "
        "Not a network-wide IDS. Attacks are simulated on an isolated network.</div>",
        unsafe_allow_html=True,
    )


if ss.page == "welcome":
    welcome_page()
    st.stop()


# ======================= DASHBOARD =======================
def reset():
    ss.hist, ss.flags, ss.alerts = [], [], []
    ss.last_level = 0
    ss.last_ts = 0
    ss.offline_since = None
    ss.start = datetime.now()


def read_latest():
    """Last row stored by backend/collector.py (or None)."""
    if not DB_PATH.exists():
        return None
    try:
        con = sqlite3.connect(DB_PATH)
        con.row_factory = sqlite3.Row
        r = con.execute("SELECT * FROM telemetry ORDER BY ts DESC LIMIT 1").fetchone()
        con.close()
    except Exception:
        return None
    if r is None:
        return None
    row = {k: (float(r[k]) if r[k] is not None else 0.0) for k in r.keys() if k != "ts"}
    row["ts"] = int(r["ts"])
    row["t"] = datetime.fromtimestamp(row["ts"] / 1000)
    return row


def process(row):
    res = det.assess(row, ss.flags)
    ss.flags = (ss.flags + [res["is_anomaly"]])[-5:]
    ss.hist = (ss.hist + [{**row, "score": res["score"], "level": res["level"],
                           "label": res["label"], "reason": res["reason"]}])[-300:]
    if res["level"] > 0 and res["level"] != ss.last_level:
        ss.alerts.append({
            "time": row["t"].strftime("%H:%M:%S"),
            "level": res["label"],
            "score": round(res["score"], 3),
            "reason": res["reason"],
        })
    ss.last_level = res["level"]


def tick_sim(scenario):
    process(generate_sample(scenario, ss.rng))


def tick_live():
    row = read_latest()
    if row is None or row["ts"] == ss.last_ts:
        return
    ss.last_ts = row.pop("ts")
    process(row)


def line_chart(df, col, title, unit, color):
    fig = go.Figure(go.Scatter(x=df["t"], y=df[col], mode="lines",
                               line=dict(color=color, width=2.5, shape="spline", smoothing=0.6),
                               fill="tozeroy", fillcolor="rgba(77,163,255,0.06)"))
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#dbe8ff")),
        yaxis_title=unit, height=270, margin=dict(l=10, r=10, t=44, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#a9c3f5"),
        xaxis=dict(gridcolor="rgba(120,170,255,0.10)", zeroline=False),
        yaxis=dict(gridcolor="rgba(120,170,255,0.10)", zeroline=False),
    )
    return fig


def glass(label, value):
    return f"<div class='glass'><div class='lbl'>{label}</div><div class='val'>{value}</div></div>"


def render(live_mode):
    if not ss.hist:
        st.info("Waiting for data... (lance backend/collector.py et verifie que l'ESP32 est allume)"
                if live_mode else "Waiting for data...")
        return
    df = pd.DataFrame(ss.hist)
    cur = ss.hist[-1]

    lvl = cur["level"]
    reason = cur["reason"]
    title = TEXT[lvl]
    icon = ICONS[lvl]
    offline = False
    age_s = 0.0
    if live_mode:
        age_s = (datetime.now() - cur["t"]).total_seconds()
        if age_s > OFFLINE_AFTER_S:
            offline = True
            lvl = 2
            title = "Connection lost"
            icon = "🔴"
            reason = f"No data from the device for {age_s:.0f} s (Wi-Fi cut or device off)"
            if ss.offline_since is None:
                ss.offline_since = cur["t"]
                ss.alerts.append({"time": datetime.now().strftime("%H:%M:%S"),
                                  "level": "Connection lost", "score": 0.0,
                                  "reason": "Device stopped sending data"})
        elif ss.offline_since is not None:
            down = (cur["t"] - ss.offline_since).total_seconds()
            ss.alerts.append({"time": datetime.now().strftime("%H:%M:%S"),
                              "level": "Connection restored", "score": 0.0,
                              "reason": f"Device back online after about {down:.0f} s"})
            ss.offline_since = None
    col = COLORS[lvl]

    st.markdown(
        f"<div class='status-banner' style='--c:{col}88;padding:18px 24px;border-radius:18px;"
        f"background:linear-gradient(90deg,{col}33,rgba(255,255,255,.04));"
        f"border:1px solid {col};color:#fff;"
        f"font-size:24px;font-weight:400'>{icon} {title}"
        f"<span style='font-size:14px;font-weight:300;margin-left:14px;color:#cfe0ff'>{reason}</span></div>",
        unsafe_allow_html=True,
    )
    st.write("")

    c = st.columns(5)
    c[0].metric("Wi-Fi RSSI", f"{cur['rssi']:.0f} dBm")
    c[1].metric("Latency", f"{cur['latency_ms']:.0f} ms")
    c[2].metric("Packet loss", f"{cur['loss_pct']:.1f} %")
    c[3].metric("Reconnects (5 min)", f"{cur['reconnects_5min']:.0f}")
    c[4].metric("Anomaly score", f"{cur['score']:.3f}", help=f"Threshold: {det.threshold:.3f}")

    st.write("")
    left, right = st.columns([3, 1])
    with left:
        a, b = st.columns(2)
        a.plotly_chart(line_chart(df, "rssi", "Wi-Fi RSSI", "dBm", "#4da3ff"), use_container_width=True)
        b.plotly_chart(line_chart(df, "latency_ms", "Latency", "ms", "#6ee7ff"), use_container_width=True)
        a2, b2 = st.columns(2)
        a2.plotly_chart(line_chart(df, "loss_pct", "Packet loss", "%", "#8ab4ff"), use_container_width=True)
        fig = line_chart(df, "score", "AI anomaly score (Isolation Forest)", "score", "#cfe3ff")
        fig.add_hline(y=det.threshold, line_dash="dash", line_color="#ff4d4d",
                      annotation_text="threshold", annotation_font_color="#ff8a8a")
        b2.plotly_chart(fig, use_container_width=True)
    with right:
        if live_mode:
            status = f"🔴 offline ({age_s:.0f} s)" if offline else "🟢 online"
            uptime = f"{cur.get('uptime_s', 0):.0f} s"
            source = "ESP32 live (ThingsBoard)"
        else:
            uptime = f"{int((datetime.now() - ss.start).total_seconds())} s"
            status = "🟢 online" if ss.running else "⏸ paused"
            source = "Simulation"
        st.markdown(
            glass("Device", "esp32_ids_01") + glass("Status", status)
            + glass("Uptime", uptime) + glass("Source", source),
            unsafe_allow_html=True)

        leds = "".join(
            f"<span class='led{' on' if i == lvl else ''}' "
            f"style='background:{COLORS[i] if i == lvl else '#2a3a5e'};"
            f"box-shadow:{('0 0 18px ' + COLORS[i]) if i == lvl else 'none'}'></span>"
            for i in (0, 1, 2))
        buz = "sounding 🔊" if lvl == 2 else "silent"
        st.markdown(
            f"<div class='glass'><div class='lbl'>Hardware LEDs</div>"
            f"<div style='margin-top:10px'>{leds}</div>"
            f"<div class='lbl' style='margin-top:10px'>Buzzer: {buz}</div></div>",
            unsafe_allow_html=True)

    st.subheader("Security alerts")
    if ss.alerts:
        st.dataframe(pd.DataFrame(ss.alerts[::-1]), use_container_width=True, hide_index=True)
    else:
        st.caption("No alerts yet.")


st.title("🛡️ AI-Powered IoT Network Monitoring and Intrusion Detection")
st.caption("Device-level monitoring of an ESP32's own Wi-Fi link. Not a network-wide IDS.")

with st.sidebar:
    st.header("Test controls")
    if st.button("← Welcome page"):
        ss.page = "welcome"
        st.rerun()
    source = st.radio("Source", ["Live ESP32 (data.db)", "Simulation"])
    live_mode = source.startswith("Live")
    if live_mode and MODEL_PATH.exists():
        det = load_real_detector(MODEL_PATH.stat().st_mtime)
        st.caption("IA: modele reel (model_real.joblib)")
    else:
        det = load_sim_detector()
        if live_mode:
            st.warning("model_real.joblib introuvable: IA simulee utilisee.")
    if source != ss.prev_source:
        reset()
        ss.prev_source = source
    if not live_mode:
        name = st.selectbox("Scenario", list(SCENARIOS.keys()))
        scenario = SCENARIOS[name]
    ss.running = st.toggle("Running", value=ss.running)
    if st.button("Reset history"):
        reset()
    st.caption("Live: lance `python collector.py` dans backend/ pour remplir data.db.")

if hasattr(st, "fragment"):
    @st.fragment(run_every=2 if ss.running else None)
    def live():
        if ss.running:
            if live_mode:
                tick_live()
            else:
                tick_sim(scenario)
        render(live_mode)
    live()
else:
    if ss.running:
        tick_live() if live_mode else tick_sim(scenario)
    render(live_mode)
    st.warning("Upgrade Streamlit (>=1.37) for automatic refresh: pip install -U streamlit")