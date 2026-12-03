"""Servicio de inferencia PC10 (Entrega 2): /health, /info, /predict + página de demo en / (con auth)."""
import base64
import io
import json
import logging
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps

from .detector import Detector

API_USER = os.getenv("API_USER", "pc10")
API_PASS = os.getenv("API_PASS", "")
INFO_TOKEN = os.getenv("INFO_TOKEN", "")
MODE = os.getenv("MODE", "b")  # a | b | c
TEAM = os.getenv("TEAM_NAME", "Planta (Equipo 02)")
STATION = os.getenv("STATION", "PC10")
BACKEND = os.getenv("MODEL_BACKEND", "yolo")
VERSION = os.getenv("MODEL_VERSION", "v0.2")
MODEL_NAME = os.getenv("MODEL_NAME", "models/v0.2/best.pt")  # ruta de los pesos
DEFECT_CLASSES = [c.strip() for c in os.getenv("DEFECT_CLASSES", "Falla").split(",") if c.strip()]
THRESHOLD = float(os.getenv("DEFECT_THRESHOLD", "0.0132"))
IMGSZ = int(os.getenv("IMGSZ", "640"))
MAX_BYTES = 10 * 1024 * 1024
ROOT = Path(__file__).resolve().parents[2]  # raíz del repo; base de las rutas relativas
LOG_PATH = ROOT / os.getenv("LOG_PATH", "logs/predictions.jsonl")
log = logging.getLogger("pc10")
_detector = None


def load_detector():
    """Devuelve el detector cargado, o None (el servicio arranca y /predict responde 503)."""
    try:
        if BACKEND != "yolo":
            raise ValueError(f"MODEL_BACKEND no soportado: {BACKEND}")
        detector = Detector(ROOT / MODEL_NAME, DEFECT_CLASSES, THRESHOLD, IMGSZ)
        detector.load()
        return detector
    except Exception:
        log.exception("no se pudo cargar el modelo")
        return None


def get_detector():
    return _detector


def data_hash():
    """Hash de datos del modelo, leído del metrics.json que acompaña a los pesos."""
    try:
        path = (ROOT / MODEL_NAME).parent / "metrics.json"
        return json.loads(path.read_text(encoding="utf-8"))["data_hash"]
    except (OSError, ValueError, KeyError):
        return None


def ultralytics_version():
    try:
        return version("ultralytics")
    except PackageNotFoundError:
        return None


@asynccontextmanager
async def lifespan(app):
    global _detector
    _detector = load_detector()
    yield


app = FastAPI(title="IMACASA PC10 - inferencia", lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url=None)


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
            "model_loaded": get_detector() is not None, "model_version": VERSION,
            "data_hash": data_hash(), "ultralytics": ultralytics_version(),
            "timestamp": datetime.now(timezone.utc).isoformat()}


def read_image(file: UploadFile):
    """Valida tipo y tamaño y devuelve la imagen RGB ya orientada según EXIF."""
    kind = (file.content_type or "").lower()
    if kind and not kind.startswith("image/") and kind != "application/octet-stream":
        raise HTTPException(400, "El tipo de contenido debe ser una imagen")
    raw = file.file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Imagen mayor a 10 MB")
    try:
        return ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    except Exception:  # Pillow lanza varios tipos según cómo esté dañado el archivo
        raise HTTPException(400, "El archivo no es una imagen válida")


def record(result):
    """Una línea por predicción, sin la imagen. Si no se puede escribir, no falla /predict."""
    line = {"timestamp": datetime.now(timezone.utc).isoformat(), "model_version": VERSION,
            "data_hash": data_hash(), "verdict": result.verdict,
            "confidence": round(result.confidence, 4), "max_score": round(result.max_score, 6),
            "n_boxes": len(result.detections), "inference_ms": round(result.inference_ms, 1)}
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
    except OSError:
        log.warning("no se pudo escribir %s", LOG_PATH)


@app.post("/predict", dependencies=[Depends(auth)])
def predict(file: UploadFile = File(...)):
    img = read_image(file)
    detector = get_detector()
    if detector is None:
        raise HTTPException(503, "Modelo no cargado")
    result = detector.predict(img)
    record(result)
    out = {"verdict": result.verdict, "confidence": round(result.confidence, 4), "mode": MODE}
    if MODE in ("b", "c"):
        out["detections"] = [
            {"bbox": bbox, "score": round(score, 4), **({"label": label} if MODE == "c" else {})}
            for bbox, score, label in result.detections]
    out["image_size"] = list(img.size)
    out["inference_ms"] = round(result.inference_ms, 1)
    return out


@app.get("/", include_in_schema=False, dependencies=[Depends(auth)])
def demo():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
