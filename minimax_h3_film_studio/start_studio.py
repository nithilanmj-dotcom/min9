from pathlib import Path
import os
import subprocess
import sys

root = Path(__file__).resolve().parent
host = os.environ.get("STREAMLIT_SERVER_ADDRESS", "127.0.0.1")
port = os.environ.get("STREAMLIT_SERVER_PORT", "8501")

cmd = [
    sys.executable, "-m", "streamlit", "run", str(root / "studio" / "app.py"),
    "--server.headless", "true",
    "--server.address", host,
    "--server.port", str(port),
]
subprocess.check_call(cmd, cwd=root)
