from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).parent
PARENT_DIR = BASE_DIR.parent


def find_free_port(preferred: int = 8080) -> int:
    for port in (preferred, 8081, 8082, 8090, 5050):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("0.0.0.0", port))
                return port
            except OSError:
                continue
    return 8080


def find_cloudflared() -> str | None:
    for candidate in (
        BASE_DIR / "cloudflared.exe",
        PARENT_DIR / "cloudflared.exe",
        shutil.which("cloudflared"),
        shutil.which("cloudflared.exe"),
    ):
        if candidate and Path(str(candidate)).exists():
            return str(candidate)
    return None


def main() -> None:
    no_tunnel = "--no-tunnel" in sys.argv
    no_browser = "--no-browser" in sys.argv
    port = find_free_port(8080)

    env = os.environ.copy()
    env["BINGO_PORT"] = str(port)
    env["PYTHONUTF8"] = "1"

    print(f"\nStarting Open House Bingo server on port {port}...")
    server_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "server:app",
            "--host",
            "0.0.0.0",
            "--port",
            str(port),
        ],
        cwd=str(BASE_DIR),
        env=env,
    )

    # Wait briefly for FastAPI startup
    for _ in range(25):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/host", timeout=1):
                break
        except Exception:
            time.sleep(0.3)

    cf_proc = None
    cf_bin = None if no_tunnel else find_cloudflared()

    if cf_bin:
        print(f"Starting Cloudflare Quick Tunnel ({cf_bin})...")
        cf_proc = subprocess.Popen(
            [cf_bin, "tunnel", "--url", f"http://127.0.0.1:{port}"],
            stderr=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        def publish_when_ready(public_url: str) -> None:
            # Give Cloudflare DNS a few seconds to propagate before first lookup
            # so Windows DNS cache does not lock onto a premature NXDOMAIN.
            time.sleep(4.5)
            is_ready = False
            for _ in range(10):
                try:
                    with urllib.request.urlopen(public_url, timeout=5) as resp:
                        if resp.status == 200:
                            is_ready = True
                            break
                except Exception:
                    if os.name == "nt":
                        subprocess.run(["ipconfig", "/flushdns"], capture_output=True)
                    time.sleep(2.5)

            if not is_ready:
                print("\n[!] Public tunnel URL took too long to resolve on this network.")
                print("    You can still play via Local Wi-Fi URL shown on the Host screen.\n")
                return

            print("\n" + "=" * 60)
            print(f"PUBLIC 4G/5G URL READY: {public_url}")
            print("=" * 60 + "\n")
            try:
                encoded = urllib.parse.quote(public_url, safe="")
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/host/set-public-url?url={encoded}",
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=3)
            except Exception:
                pass

        def watch_tunnel() -> None:
            assert cf_proc and cf_proc.stderr
            found_url: str | None = None
            published = False
            for line in cf_proc.stderr:
                m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line)
                if m and not found_url:
                    found_url = m.group(0)
                    print(f"Tunnel created ({found_url}), waiting for DNS & connection...")
                if found_url and not published and "Registered tunnel connection" in line:
                    published = True
                    threading.Thread(target=publish_when_ready, args=(found_url,), daemon=True).start()
            # Keep draining cf_proc.stderr until process exits so pipe buffer never stalls!

        threading.Thread(target=watch_tunnel, daemon=True).start()
    else:
        print("Running in Local Wi-Fi mode (no cloudflared tunnel).")

    host_url = f"http://127.0.0.1:{port}/host"
    print(f"Host Big Screen: {host_url}")
    print("Press Ctrl+C in this window to stop the server.\n")
    if not no_browser:
        webbrowser.open(host_url)

    try:
        server_proc.wait()
    except KeyboardInterrupt:
        print("\nShutting down Open House Bingo...")
    finally:
        if cf_proc and cf_proc.poll() is None:
            cf_proc.terminate()
        if server_proc.poll() is None:
            server_proc.terminate()


if __name__ == "__main__":
    main()
