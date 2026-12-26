"""Start the classroom portal from Google Colab and print a session link."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("PORT", "48721"))


def wait_for_port(port: int, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.4)
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.3)
    raise RuntimeError(f"Flask did not start on port {port}")


def colab_session_url(port: int) -> str | None:
    try:
        from google.colab.output import eval_js
    except ImportError:
        return None
    return str(eval_js(f"google.colab.kernel.proxyPort({port})"))


def main() -> None:
    env = os.environ.copy()
    env["PORT"] = str(PORT)
    flask_proc = subprocess.Popen(
        [sys.executable, str(ROOT / "app.py"), "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=ROOT,
        env=env,
    )
    try:
        wait_for_port(PORT)
        local_url = f"http://127.0.0.1:{PORT}"
        print(f"Local Colab address: {local_url}")
        session_url = colab_session_url(PORT)
        if session_url:
            print("Open the classroom portal in this Colab session:")
            print(session_url)
        else:
            print("Open the local address above from this machine.")
        flask_proc.wait()
    finally:
        if flask_proc.poll() is None:
            flask_proc.terminate()


if __name__ == "__main__":
    main()
