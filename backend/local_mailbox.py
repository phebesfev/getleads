"""Local mailbox that only accepts test mail on this computer."""

from __future__ import annotations

import base64
import socket
import threading
from pathlib import Path
from uuid import uuid4

HOST = "127.0.0.1"
PORT = 1025
USER = "getleads@localhost"
PASSWORD = "getleads-test"
OUT = Path(__file__).resolve().parent / "data" / "last_test_email.txt"
INBOX = Path(__file__).resolve().parent / "data" / "inbox"


def handle(conn: socket.socket) -> None:
    reader = conn.makefile("rb")

    def send(line: str) -> None:
        conn.sendall((line + "\r\n").encode())

    send("220 localhost GetLeads test mailbox")
    collecting = False
    lines: list[str] = []
    try:
        while True:
            raw = reader.readline()
            if not raw:
                break
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if collecting:
                if line == ".":
                    OUT.parent.mkdir(parents=True, exist_ok=True)
                    INBOX.mkdir(parents=True, exist_ok=True)
                    message = "\n".join(lines)
                    OUT.write_text(message, encoding="utf-8")
                    (INBOX / f"{uuid4().hex}.eml").write_text(message, encoding="utf-8")
                    lines = []
                    collecting = False
                    send("250 message accepted")
                else:
                    lines.append(line[1:] if line.startswith("..") else line)
                continue
            parts = line.split(" ")
            cmd = parts[0].upper()
            if cmd in {"EHLO", "HELO"}:
                send("250-localhost")
                send("250 AUTH LOGIN PLAIN")
            elif cmd == "AUTH":
                mechanism = parts[1].upper() if len(parts) > 1 else ""
                if mechanism == "PLAIN":
                    blob = parts[2] if len(parts) > 2 else ""
                    if not blob:
                        send("334 ")
                        blob = reader.readline().decode().strip()
                    decoded = base64.b64decode(blob).decode("utf-8", "replace").split("\0")
                    user, password = decoded[-2], decoded[-1]
                    send("235 authenticated" if user == USER and password == PASSWORD else "535 rejected")
                elif mechanism == "LOGIN":
                    send("334 " + base64.b64encode(b"Username:").decode())
                    user = base64.b64decode(reader.readline().strip()).decode()
                    send("334 " + base64.b64encode(b"Password:").decode())
                    password = base64.b64decode(reader.readline().strip()).decode()
                    send("235 authenticated" if user == USER and password == PASSWORD else "535 rejected")
                else:
                    send("504 unsupported")
            elif cmd == "DATA":
                collecting = True
                send("354 start mail")
            elif cmd == "QUIT":
                send("221 bye")
                break
            else:
                send("250 ok")
    finally:
        conn.close()


def main() -> None:
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(8)
    print(f"test mailbox on {HOST}:{PORT}", flush=True)
    while True:
        conn, _addr = server.accept()
        threading.Thread(target=handle, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()
