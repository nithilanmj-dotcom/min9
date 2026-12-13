import streamlit.web.cli as stcli
from pathlib import Path

app = Path(__file__).with_name("app.py")
stcli.main(["run", str(app), "--server.headless", "true"])
