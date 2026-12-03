"""Las mismas llamadas de la prueba en vivo.

Uso: python smoke_test.py https://<url> <usuario>:<clave> imagen.jpg
"""
import base64
import json
import sys
import urllib.error
import urllib.request
import uuid


def call(url, cred=None, image=None):
    headers, data = {"ngrok-skip-browser-warning": "1"}, None
    if cred:
        headers["Authorization"] = "Basic " + base64.b64encode(cred.encode()).decode()
    if image:
        b = uuid.uuid4().hex
        with open(image, "rb") as f:
            payload = f.read()
        data = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="x.jpg"\r\n'
                f"Content-Type: image/jpeg\r\n\r\n").encode() + payload + f"\r\n--{b}--\r\n".encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={b}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=60) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def main(base, cred, image):
    base = base.rstrip("/")
    status, body = call(f"{base}/predict", cred, image)
    print(body)
    d = json.loads(body) if status == 200 else {}
    checks = [
        ("GET /health -> 200", call(f"{base}/health")[0] == 200),
        ("GET /info sin auth -> 401", call(f"{base}/info")[0] == 401),
        ("GET /info con auth -> 200", call(f"{base}/info", cred)[0] == 200),
        ("POST /predict -> 200", status == 200),
        ("contrato /predict", d.get("verdict") in ("OK", "DEFECTO")
         and {"confidence", "mode", "image_size", "inference_ms"} <= d.keys()),
    ]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    sys.exit(0 if all(ok for _, ok in checks) else 1)


if __name__ == "__main__":
    main(*sys.argv[1:4])
