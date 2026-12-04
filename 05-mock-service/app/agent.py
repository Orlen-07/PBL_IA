"""Agente de actualización: consulta al servidor central qué versión toca y la aplica. Solo si hay CENTRAL_URL."""
import hashlib
import json
import logging
import os
import socket
import threading
import time
import urllib.request
from pathlib import Path

from . import telemetry

log = logging.getLogger("agent")
FILES = ("model.onnx", "model.json")


def http(url: str, token: str, payload: dict | None = None) -> bytes:
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Authorization": f"Bearer {token}",
                                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


class Agent:
    def __init__(self, url, token, machine, station, folder, swap, current, fetch=http):
        self.url, self.token, self.machine, self.station = url.rstrip("/"), token, machine, station
        self.folder, self.swap, self.current, self.fetch = Path(folder), swap, current, fetch
        self.failed, self.error = None, ""

    def download(self, version: str, hashes: dict) -> str:
        dest = self.folder / version
        dest.mkdir(parents=True, exist_ok=True)
        for name in FILES:
            blob = self.fetch(f"{self.url}/models/{version}/{name}", self.token)
            if hashlib.sha256(blob).hexdigest() != hashes[name]:
                raise ValueError(f"SHA-256 distinto en {name}")
            (dest / name).write_bytes(blob)
        return str(dest / "model.onnx")

    def sync(self) -> None:
        """Un ciclo: reportar estado, recibir la versión deseada y aplicarla si cambió."""
        report = {"machine": self.machine, "station": self.station, "version": self.current(), "error": self.error}
        report["telemetry"] = telemetry.drain()
        try:
            want = json.loads(self.fetch(f"{self.url}/sync", self.token, report))
        except Exception:
            telemetry.restore(report["telemetry"])  # se reintenta en el siguiente ciclo
            raise
        version = want["version"]
        if version == self.current():
            self.error, self.failed = "", None
        elif version and version != self.failed:
            try:
                self.swap(self.download(version, want["sha256"]))
                self.error, self.failed = "", None
                log.info("Modelo %s activo", version)
            except Exception as e:
                self.failed, self.error = version, f"{version}: {e}"[:300]
                log.exception("No se pudo aplicar %s", version)


def start(swap, current) -> None:
    url = os.getenv("CENTRAL_URL")
    if not url:
        return
    agent = Agent(url, os.environ["FLEET_TOKEN"], os.getenv("MACHINE_ID") or socket.gethostname(),
                  os.getenv("STATION", "PC10"), os.getenv("MODEL_CACHE", "/tmp/models"), swap, current)

    def loop():
        while True:
            try:
                agent.sync()
            except Exception as e:
                log.warning("Servidor central no disponible: %s", e)
            time.sleep(float(os.getenv("SYNC_SECONDS", "10")))

    threading.Thread(target=loop, daemon=True).start()
