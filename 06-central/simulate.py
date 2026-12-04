"""Envía las fotos de /examples a todas las máquinas, por turnos. Uso: python simulate.py [rondas]"""
import os
import socket
import sys
import urllib.request
from pathlib import Path


def run(token: str, rounds: int = 35, progress=lambda done, total, failed: None) -> None:
    machines = sorted({i[4][0] for i in socket.getaddrinfo("edge", 8000, socket.AF_INET)})
    photos = sorted(Path("/examples").glob("*.jpeg"))
    if not photos:
        raise RuntimeError("No hay fotos en /examples")
    failed = 0
    for i in range(rounds):
        data = photos[i % len(photos)].read_bytes()
        body = (b'--x\r\nContent-Disposition: form-data; name="file"; filename="p.jpg"\r\n'
                b"Content-Type: image/jpeg\r\n\r\n" + data + b"\r\n--x--\r\n")
        for ip in machines:
            req = urllib.request.Request(f"http://{ip}:8000/predict", data=body, headers={
                "Authorization": "Bearer " + token, "Content-Type": "multipart/form-data; boundary=x"})
            try:
                urllib.request.urlopen(req, timeout=60).read()
            except OSError:
                failed += 1
        progress(i + 1, rounds, failed)


if __name__ == "__main__":
    run(os.environ["FLEET_TOKEN"], int(sys.argv[1]) if len(sys.argv) > 1 else 35,
        lambda d, t, f: print(f"ronda {d}/{t} ({f} fallos)", flush=True))
