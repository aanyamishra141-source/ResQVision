"""Start the Flask server and open the browser once it responds."""
from __future__ import annotations

import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL = "http://127.0.0.1:5000/"


def server_is_ready() -> bool:
    try:
        with urllib.request.urlopen(URL, timeout=1.5) as response:
            return response.status < 500
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def main() -> int:
    app_file = ROOT / "app.py"
    if not app_file.exists():
        print(f"[ERROR] Cannot find {app_file}")
        return 1

    # Use the virtual-environment interpreter selected by run.bat.
    process = subprocess.Popen([sys.executable, str(app_file)], cwd=ROOT)
    print("Waiting for the local server", flush=True)
    deadline = time.monotonic() + 35
    browser_opened = False

    try:
        while time.monotonic() < deadline:
            code = process.poll()
            if code is not None:
                print(f"[ERROR] Flask exited during startup (exit code {code}).", flush=True)
                return code or 1
            if server_is_ready():
                print(f"\nResQVision is ready: {URL}", flush=True)
                print("Opening your default browser...", flush=True)
                webbrowser.open(URL)
                browser_opened = True
                break
            print(".", end="", flush=True)
            time.sleep(1)

        if not browser_opened:
            print("\n[ERROR] The server did not respond within 35 seconds.", flush=True)
            print("Check the Flask error above. If port 5000 is already in use, close the other ResQVision window.", flush=True)
            process.terminate()
            return 1

        return process.wait()
    except KeyboardInterrupt:
        print("\nStopping ResQVision...", flush=True)
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
