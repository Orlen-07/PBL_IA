"""Servicio de inferencia PC10 (Entrega 2): /health, /info, /predict + página de demo en / (con auth)."""
import base64
import io
import os
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError

from .detector import Detector

API_USER = os.getenv("API_USER", "pc10")
API_PASS = os.getenv("API_PASS", "")
INFO_TOKEN = os.getenv("INFO_TOKEN", "")
MODE = os.getenv("MODE", "a")  # a | b | c
TEAM = os.getenv("TEAM_NAME", "Planta (Equipo 02)")
STATION = os.getenv("STATION", "PC10")
VERSION = os.getenv("MODEL_VERSION", "2.0.0")
MODEL_NAME = os.getenv("MODEL_NAME", "yolov8n-placeholder")
MODEL_PATH = os.getenv("MODEL_PATH", "/models/best.pt")
IMGSZ = int(os.getenv("IMGSZ", "640"))
THRESHOLD = float(os.getenv("DEFECT_THRESHOLD", "0.25"))
MAX_BYTES = 10 * 1024 * 1024

app = FastAPI(title="IMACASA PC10 - inferencia",
              docs_url=None, redoc_url=None, openapi_url=None)
_detector = None


def get_detector():
    global _detector
    if _detector is None and Path(MODEL_PATH).is_file():
        _detector = Detector(MODEL_PATH, IMGSZ, THRESHOLD)
    return _detector


def auth(request: Request):
    """Acepta Basic (usuario:contraseña) y Bearer (token del CP1)."""
    h, ok = request.headers.get("authorization", ""), False
    if h.startswith("Basic ") and API_PASS:
        try:
            u, p = base64.b64decode(h[6:]).decode().split(":", 1)
            ok = secrets.compare_digest(u, API_USER) and secrets.compare_digest(p, API_PASS)
        except Exception:
            ok = False
    elif h.startswith("Bearer ") and INFO_TOKEN:
        ok = secrets.compare_digest(h[7:], INFO_TOKEN)
    if not ok:
        raise HTTPException(401, "Unauthorized",
                            headers={"WWW-Authenticate": 'Basic realm="imacasa"'})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/info", dependencies=[Depends(auth)])
def info():
    # Claves en inglés y español: se puede dejar una sola cuando se confirme el formato.
    return {"team": TEAM, "equipo": TEAM, "station": STATION, "estacion": STATION,
            "version": VERSION, "mode": MODE, "modo": MODE,
            "model": MODEL_NAME, "modelo": MODEL_NAME,
            "timestamp": datetime.now(timezone.utc).isoformat()}


@app.post("/predict", dependencies=[Depends(auth)])
def predict(file: UploadFile = File(...)):
    raw = file.file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Imagen mayor a 10 MB")
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "El archivo no es una imagen válida")
    det = get_detector()
    if det is None:
        raise HTTPException(503, "Modelo no cargado")
    t0 = time.perf_counter()
    verdict, conf, dets = det.predict(img)
    out = {"verdict": verdict, "confidence": round(conf, 4), "mode": MODE}
    if MODE in ("b", "c"):
        out["detections"] = [d if MODE == "c" else {k: v for k, v in d.items() if k != "label"}
                             for d in dets]
    out["image_size"] = list(img.size)
    out["inference_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return out


@app.get("/", include_in_schema=False, dependencies=[Depends(auth)])
def demo():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
