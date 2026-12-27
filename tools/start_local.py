"""Run the backend and Angular development server together from one terminal."""

import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def port_available(port: int) -> bool:
    with socket.socket() as sock:
        return sock.connect_ex(("127.0.0.1", port)) != 0


def wait_ready(process: subprocess.Popen, url: str, timeout: int = 90) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Service stopped with exit code {process.returncode}.")
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(1)
    raise RuntimeError(f"Service not ready: {url}")


def main() -> int:
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm or not (ROOT / "frontend/node_modules").is_dir():
        print(
            "Frontend dependencies missing. Run npm ci in frontend first.",
            file=sys.stderr,
        )
        return 1
    for port in (8000, 4200):
        if not port_available(port):
            print(
                f"Port {port} already in use. Stop the old Shopwise server first.",
                file=sys.stderr,
            )
            return 1
    processes = []
    try:
        backend = subprocess.Popen(
            [sys.executable, str(ROOT / "tools" / "run_local.py")],
            cwd=ROOT,
            start_new_session=os.name != "nt",
        )
        processes.append(backend)
        wait_ready(backend, "http://127.0.0.1:8000/ready")
        frontend = subprocess.Popen(
            [npm, "start"], cwd=ROOT / "frontend", start_new_session=os.name != "nt"
        )
        processes.append(frontend)
        wait_ready(frontend, "http://127.0.0.1:4200/", timeout=120)
        print(
            "\nShopwise ready: http://127.0.0.1:4200/\nPress Ctrl+C to stop both servers.",
            flush=True,
        )
        while all(p.poll() is None for p in processes):
            time.sleep(1)
        print("A Shopwise service stopped.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0
    except (RuntimeError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    finally:
        for p in reversed(processes):
            if p.poll() is None:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(p.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
                else:
                    try:
                        os.killpg(p.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
        for p in processes:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    raise SystemExit(main())
