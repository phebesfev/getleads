"""Auto-restart wrapper for server.py when Python/env files change.

Usage:
  python dev_server.py

Keeps the backend on the latest code without a pip watcher dependency.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVER = ROOT / "server.py"
WATCH_GLOBS = ("*.py", ".env", ".env.*")
IGNORE_DIRS = {".venv", "__pycache__", "data", ".git"}
POLL_SECS = 0.6
DEBOUNCE_SECS = 0.4

def snapshot() -> dict[str, float]:
    out: dict[str, float] = {}
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in IGNORE_DIRS for part in path.parts):
            continue
        if path.suffix == ".py" or path.name == ".env" or path.name.startswith(".env."):
            try:
                out[str(path)] = path.stat().st_mtime
            except OSError:
                pass
    return out

def start_server() -> subprocess.Popen[bytes]:
    print(f"[dev] starting {SERVER.name} …", flush=True)
    return subprocess.Popen(
        [sys.executable, "-u", str(SERVER)],
        cwd=str(ROOT),
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    )

def stop_server(proc: subprocess.Popen[bytes] | None) -> None:
    if not proc or proc.poll() is not None:
        return
    print("[dev] stopping server …", flush=True)
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except (ProcessLookupError, PermissionError, AttributeError):
            proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

def main() -> None:
    if not SERVER.exists():
        print(f"[dev] missing {SERVER}", file=sys.stderr)
        sys.exit(1)

    prev = snapshot()
    proc = start_server()
    print(f"[dev] watching {ROOT} for .py / .env changes (Ctrl+C to stop)", flush=True)

    try:
        while True:
            time.sleep(POLL_SECS)
            if proc.poll() is not None:
                code = proc.returncode
                print(f"[dev] server exited ({code}) - restarting in 1s …", flush=True)
                time.sleep(1)
                prev = snapshot()
                proc = start_server()
                continue

            cur = snapshot()
            if cur != prev:
                changed = sorted(set(cur) | set(prev))
                names = [
                    Path(p).name
                    for p in changed
                    if cur.get(p) != prev.get(p)
                ]
                print(f"[dev] change detected: {', '.join(names[:8]) or 'files'} - reload", flush=True)
                time.sleep(DEBOUNCE_SECS)
                stop_server(proc)
                time.sleep(0.3)
                prev = snapshot()
                proc = start_server()
    except KeyboardInterrupt:
        print("\n[dev] shutting down", flush=True)
    finally:
        stop_server(proc)

if __name__ == "__main__":
    main()
