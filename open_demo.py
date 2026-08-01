"""Wait for the local Flask server, then open the icon-only local widget."""
from __future__ import annotations

import time
import urllib.request
import webbrowser

URL = "http://127.0.0.1:5000/"
HEALTH = "http://127.0.0.1:5000/health"

for _ in range(60):
    try:
        with urllib.request.urlopen(HEALTH, timeout=1) as response:
            if response.status == 200:
                webbrowser.open(URL)
                break
    except Exception:
        time.sleep(0.5)
