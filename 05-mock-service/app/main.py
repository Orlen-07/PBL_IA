"""Servicio de inferencia PC10 (Entrega 2): /health, /info, /predict, trazabilidad y página de demo."""
import base64
import hashlib
import io
import json
import logging
import os
import random
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

from . import agent, telemetry
from .detector import load_detector

API_USER = os.getenv("API_USER", "pc10")
API_PASS = os.getenv("API_PASS", "")
INFO_TOKEN = os.getenv("INFO_TOKEN", "")
MODE = os.getenv("MODE", "b")  # el modelo localiza una sola clase de defecto: modo b
TEAM = os.getenv("TEAM_NAME", "Planta (Equipo 02)")
STATION = os.getenv("STATION", "PC10")
MODEL_PATH = os.getenv("MODEL_PATH", "/models/best.pt")
REGISTRY_PATH = os.getenv("REGISTRY_PATH", "/models/registry.json")
IMGSZ = int(os.getenv("IMGSZ", "960"))
THRESHOLD = float(os.getenv("DEFECT_THRESHOLD", "0.25"))
REVIEW_LOW = float(os.getenv("REVIEW_LOW", "0.10"))
REVIEW_HIGH = float(os.getenv("REVIEW_HIGH", "0.50"))
AUDIT_RATE = float(os.getenv("AUDIT_RATE", "0.05"))  # fracción de los OK que QA revisa al azar
LOG_DIR = Path(os.getenv("LOG_DIR", "/data"))
SAVE_IMAGES = os.getenv("SAVE_IMAGES", "0") == "1"
MAX_BYTES = 10 * 1024 * 1024

log = logging.getLogger("inference")
_detector = None
_swapping = False


def model_meta() -> dict:
    """Identifica el peso cargado por su SHA-256 y lo busca en el registro de modelos."""
    path = Path(MODEL_PATH)
    sha = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    try:
        models = json.loads(Path(REGISTRY_PATH).read_text(encoding="utf-8"))["models"]
    except (OSError, ValueError, KeyError):
        models = []
    entry = next((m for m in models if m.get("sha256") == sha), {})
    return {"model": entry.get("name", "no-registrado"), "version": entry.get("model_version", "no-registrado"),
            "model_sha256": sha, "data_version": entry.get("data_version", "no-registrado")}


def get_detector():
    global _detector
    if _detector is None and not _swapping and Path(MODEL_PATH).is_file():
        _detector = load_detector(MODEL_PATH, IMGSZ, THRESHOLD)
    return _detector


def swap_model(path: str) -> None:
    """Cambio en frío: se libera el modelo actual antes de cargar el nuevo. Si falla, vuelve el anterior."""
    global _detector, _swapping, MODEL_PATH
    _swapping = True
    try:
        _detector = None
        try:
            _detector = load_detector(path, IMGSZ, THRESHOLD)
            MODEL_PATH = path
        except Exception:
            if Path(MODEL_PATH).is_file():
                _detector = load_detector(MODEL_PATH, IMGSZ, THRESHOLD)
            raise
    finally:
        _swapping = False


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        get_detector()  # se carga al arrancar para que la primera pieza no espere
    except Exception:
        log.exception("No se pudo cargar el modelo")
    agent.start(swap_model, lambda: getattr(_detector, "meta", {}).get("version"))
    yield


app = FastAPI(title="IMACASA PC10 - inferencia", lifespan=lifespan)


def auth(request: Request):
    """Acepta Basic (usuario:contraseña) y Bearer (token)."""
    h, ok = request.headers.get("authorization", ""), False
    if h.startswith("Basic ") and API_PASS:
        try:
            u, p = base64.b64decode(h[6:]).decode().split(":", 1)
            user_ok = secrets.compare_digest(u.encode(), API_USER.encode())
            ok = secrets.compare_digest(p.encode(), API_PASS.encode()) and user_ok
        except (ValueError, UnicodeDecodeError):
            ok = False
    elif h.startswith("Bearer ") and INFO_TOKEN:
        ok = secrets.compare_digest(h[7:].encode(), INFO_TOKEN.encode())
    if not ok:
        raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate": 'Basic realm="imacasa"'})


def append_log(name: str, record: dict) -> None:
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with (LOG_DIR / name).open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        log.warning("No se pudo escribir %s en %s", name, LOG_DIR)


def read_log(name: str) -> list[dict]:
    try:
        return [json.loads(x) for x in (LOG_DIR / name).read_text(encoding="utf-8").splitlines() if x]
    except OSError:
        return []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/info", dependencies=[Depends(auth)])
def info():
    meta = getattr(_detector, "meta", None) or model_meta()
    return {"team": TEAM, "station": STATION, "mode": MODE, "threshold": THRESHOLD, **meta,
            "timestamp": datetime.now(timezone.utc).isoformat()}


@app.post("/predict", dependencies=[Depends(auth)])
def predict(response: Response, file: UploadFile = File(...)):
    raw = file.file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Imagen mayor a 10 MB")
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(400, "El archivo no es una imagen válida") from None
    det = get_detector()
    if det is None:
        raise HTTPException(503, "Modelo no cargado")
    t0 = time.perf_counter()
    verdict, conf, dets, top = det.predict(img)
    ms = round((time.perf_counter() - t0) * 1000, 1)

    out = {"verdict": verdict, "confidence": round(conf, 4), "mode": MODE}
    if MODE in ("b", "c"):
        out["detections"] = [d if MODE == "c" else {k: v for k, v in d.items() if k != "label"} for d in dets]
    out["image_size"] = list(img.size)
    out["inference_ms"] = ms

    # Trazabilidad en cabeceras y bitácora: el cuerpo respeta el contrato.
    rid, meta = uuid.uuid4().hex, getattr(det, "meta", None) or model_meta()
    review = REVIEW_LOW <= top < REVIEW_HIGH
    audit = verdict == "OK" and not review and random.random() < AUDIT_RATE  # auditoría al azar de OK
    response.headers["X-Request-ID"] = rid
    response.headers["X-Model-Version"] = meta["version"]
    response.headers["X-Needs-Review"] = "1" if review else "0"
    response.headers["X-Audit"] = "1" if audit else "0"
    telemetry.record(meta["version"], verdict, top, ms)
    sha = hashlib.sha256(raw).hexdigest()
    append_log("predictions.jsonl", {"request_id": rid, "ts": datetime.now(timezone.utc).isoformat(),
                                     "image_sha256": sha, "verdict": verdict, "top_score": round(top, 4),
                                     "needs_review": review, "audit": audit, "inference_ms": ms,
                                     "n_detections": len(dets), **meta})
    if SAVE_IMAGES:
        try:
            (LOG_DIR / "images").mkdir(parents=True, exist_ok=True)
            img.save(LOG_DIR / "images" / f"{rid}.jpg", quality=92)
        except OSError:
            log.warning("No se pudo guardar la imagen %s", rid)
    return out


class Feedback(BaseModel):
    request_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    true_verdict: Literal["OK", "DEFECTO"]
    notes: str = Field("", max_length=400)


@app.post("/feedback", status_code=201, dependencies=[Depends(auth)])
def feedback(body: Feedback):
    """QA confirma o corrige el veredicto (humano en el bucle)."""
    if not any(p["request_id"] == body.request_id for p in read_log("predictions.jsonl")):
        raise HTTPException(404, "request_id desconocido")
    append_log("feedback.jsonl", {"ts": datetime.now(timezone.utc).isoformat(), **body.model_dump()})
    return {"saved": True}


@app.get("/stats", dependencies=[Depends(auth)])
def stats(last: int = 200):
    preds = read_log("predictions.jsonl")[-max(1, min(last, 5000)):]
    verdicts = {p["request_id"]: p["verdict"] for p in read_log("predictions.jsonl")}
    fb = {f["request_id"]: f["true_verdict"] for f in read_log("feedback.jsonl")}
    n = len(preds)
    return {"n": n,
            "defect_rate": round(sum(p["verdict"] == "DEFECTO" for p in preds) / n, 4) if n else None,
            "review_rate": round(sum(p["needs_review"] for p in preds) / n, 4) if n else None,
            "audit_n": sum(bool(p.get("audit")) for p in preds),
            "audit_disagreements": sum(bool(p.get("audit")) and fb.get(p["request_id"], p["verdict"]) != p["verdict"]
                                       for p in preds),
            "mean_top_score": round(sum(p["top_score"] for p in preds) / n, 4) if n else None,
            "feedback_n": len(fb),
            "feedback_disagreements": sum(verdicts.get(k) != v for k, v in fb.items())}


@app.get("/history", dependencies=[Depends(auth)])
def history(limit: int = 20000):
    """Bitácora de inspecciones con la última respuesta de QA, para el historial y las gráficas."""
    preds = read_log("predictions.jsonl")
    fb = {f["request_id"]: f["true_verdict"] for f in read_log("feedback.jsonl")}
    keys = ("request_id", "ts", "verdict", "top_score", "needs_review", "audit", "inference_ms", "n_detections")
    last = preds[-max(1, min(limit, 100000)):]
    return {"total": len(preds),
            "items": [{**{k: p.get(k) for k in keys}, "qa": fb.get(p["request_id"])} for p in last]}


@app.get("/", include_in_schema=False)
def demo():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
