# Dashboard (Streamlit)

Run from the project root:

    pip install -r requirements.txt
    streamlit run dashboard/app.py

Opens http://localhost:8501. Currently fed by simulated telemetry (sim.py);
Stage 4 connects it to real ThingsBoard data. Pick a scenario in the sidebar to see
the status banner, charts, virtual LEDs and the alert table react.
