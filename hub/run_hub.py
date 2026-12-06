"""
Local Browser Launcher for ORBIT CV Command Hub.
Automatically picks a free port (prefers 8000) and opens the default browser.
"""

import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

HUB_DIR = Path(__file__).resolve().parent
REPO_ROOT = HUB_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import uvicorn


def find_free_port(preferred: int = 8000) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def open_browser(url: str):
    time.sleep(1.3)
    webbrowser.open(url)


if __name__ == "__main__":
    port = find_free_port(8000)
    url = f"http://127.0.0.1:{port}"
    print("=" * 60)
    print("ORBIT UAV - Computer Vision Command Hub")
    print(f"URL: {url}")
    print("=" * 60)
    threading.Thread(target=open_browser, args=(url,), daemon=True).start()
    uvicorn.run("hub.backend.main:app", host="127.0.0.1", port=port, reload=False)
