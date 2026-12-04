"""Envía las fotos de /examples a todas las máquinas, por turnos. Uso: python simulate.py [rondas]"""
import os
import socket
import sys
import urllib.request
from pathlib import Path

machines = sorted({i[4][0] for i in socket.getaddrinfo("edge", 8000, socket.AF_INET)})
photos = sorted(Path("/examples").glob("*.jpeg"))
if not photos:
    sys.exit("No hay fotos en /examples")
rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 35
failed = 0
for i in range(rounds):
    data = photos[i % len(photos)].read_bytes()
    body = (b'--x\r\nContent-Disposition: form-data; name="file"; filename="p.jpg"\r\n'
            b"Content-Type: image/jpeg\r\n\r\n" + data + b"\r\n--x--\r\n")
    for ip in machines:
        req = urllib.request.Request(f"http://{ip}:8000/predict", data=body, headers={
            "Authorization": "Bearer " + os.environ["FLEET_TOKEN"], "Content-Type": "multipart/form-data; boundary=x"})
        try:
            urllib.request.urlopen(req, timeout=60).read()
        except OSError:
            failed += 1
    print(f"ronda {i + 1}/{rounds} ({len(machines)} máquinas, {failed} fallos)", flush=True)
