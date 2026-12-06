"""
ORBIT UAV - Computer Vision Command Hub (Native Windows Desktop App)
Launches the embedded FastAPI backend on an automatically chosen free port
and opens the app inside a dedicated native desktop window (via pywebview),
with a seamless Microsoft Edge --app fallback if needed.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

HUB_DIR = Path(__file__).resolve().parent
REPO_ROOT = HUB_DIR.parent
DATA_DIR = HUB_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = DATA_DIR / "desktop_app.log"
ICON_PATH = HUB_DIR / "orbit_hub.ico"

# Ensure pythonw.exe (where stdout/stderr are None) never crashes uvicorn logging
if sys.stdout is None:
    sys.stdout = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
if sys.stderr is None:
    sys.stderr = sys.stdout

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def find_free_port(preferred: int = 8765) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def wait_for_health(url: str, timeout: float = 15.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.15)
    return False


def start_backend(port: int):
    import uvicorn
    from hub.backend.main import app

    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        log_config=None,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    return server


def launch_edge_app_fallback(url: str) -> bool:
    edge_paths = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    edge_exe = next((p for p in edge_paths if os.path.exists(p)), None)
    if not edge_exe:
        webbrowser.open(url)
        return False

    profile_dir = str(DATA_DIR / "edge_app_profile")
    proc = subprocess.Popen([
        edge_exe,
        f"--app={url}",
        f"--user-data-dir={profile_dir}",
        "--window-size=1360,860",
        "--no-first-run",
    ])
    proc.wait()
    return True


def main():
    port = find_free_port(8765)
    base_url = f"http://127.0.0.1:{port}"
    server = start_backend(port)

    if not wait_for_health(f"{base_url}/api/health", timeout=15.0):
        print("Backend failed to start.")
        return

    try:
        import webview

        storage_dir = str(DATA_DIR / "webview_storage")
        os.makedirs(storage_dir, exist_ok=True)

        webview.create_window(
            title="ORBIT UAV — Computer Vision Command Hub",
            url=base_url,
            width=1360,
            height=860,
            min_size=(960, 640),
            background_color="#0f172a",
            text_select=True,
            zoomable=True,
        )
        webview.start(
            private_mode=False,
            storage_path=storage_dir,
            icon=str(ICON_PATH) if ICON_PATH.exists() else None,
        )
    except Exception as exc:
        print(f"pywebview launch fallback ({exc}), using Edge App mode...")
        launch_edge_app_fallback(base_url)
    finally:
        server.should_exit = True


if __name__ == "__main__":
    main()
