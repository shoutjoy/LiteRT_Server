"""Per-user process lock and local IPC for restoring the existing window."""
import json
import os
from pathlib import Path
import secrets
import socket
import time


class SingleInstance:
    def __init__(self, directory):
        self.path = Path(directory) / "studio-instance.lock"
        self.file = None
        self.listener = None
        self.token = secrets.token_hex(24)

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = self.path.open("a+b")
        self.file.seek(0, 2)
        if not self.file.tell():
            self.file.write(b" ")
            self.file.flush()
        self.file.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.close()
            self.file = None
            self.notify_existing()
            return False
        try:
            self.listener = socket.socket()
            self.listener.bind(("127.0.0.1", 0))
            self.listener.listen(4)
            self.listener.setblocking(False)
            # Byte zero stays reserved for the OS lock, including on Windows.
            self.file.seek(1)
            self.file.truncate()
            self.file.write(json.dumps([self.listener.getsockname()[1], self.token]).encode())
            self.file.flush()
        except Exception:
            self.close()
            raise
        return True

    def notify_existing(self):
        for _ in range(20):
            try:
                with self.path.open("rb") as source:
                    source.seek(1)
                    port, token = json.load(source)
                with socket.create_connection(("127.0.0.1", port), timeout=.2) as client:
                    client.sendall(token.encode())
                return
            except (OSError, ValueError, TypeError):
                time.sleep(.1)

    def poll(self):
        try:
            client, _ = self.listener.accept()
        except BlockingIOError:
            return False
        with client:
            client.settimeout(.1)
            try:
                return secrets.compare_digest(client.recv(128), self.token.encode())
            except OSError:
                return False

    def close(self):
        if self.listener:
            self.listener.close()
            self.listener = None
        if self.file:
            # Closing releases the lock even after an abnormal process exit.
            self.file.close()
            self.file = None
