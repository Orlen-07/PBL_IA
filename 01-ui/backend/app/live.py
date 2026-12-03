"""Inspección real: reenvía la foto al servicio de inferencia y registra el resultado en la UI."""
import base64
import json
import os
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .broker import broker
from .config import BASE_DIR, SEED_DIR
from .db import get_db
from .models import Inspection, User
from .security import current_user
from .sim import next_serial, serialize

router = APIRouter(prefix="/api")
MAX_BYTES = 10 * 1024 * 1024


def _setting(key: str, default: str = "") -> str:
    """Variable de entorno o, si falta, el .env del servicio de inferencia."""
    if os.getenv(key):
        return os.environ[key]
    env = BASE_DIR.parent.parent / "05-mock-service" / ".env"
    if env.is_file():
        for line in env.read_text(encoding="utf-8").splitlines():
            k, sep, v = line.partition("=")
            if sep and k.strip() == key:
                return v.strip().strip("\"'")
    return default


def call_inference(raw: bytes) -> tuple[dict, str]:
    b = uuid.uuid4().hex
    body = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="pieza.jpg"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n").encode() + raw + f"\r\n--{b}--\r\n".encode()
    cred = f"{_setting('API_USER', 'pc10')}:{_setting('API_PASS')}"
    req = urllib.request.Request(
        _setting("INFERENCE_URL", "http://127.0.0.1:8000") + "/predict", data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={b}",
                 "Authorization": "Basic " + base64.b64encode(cred.encode()).decode()})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read()), r.headers.get("X-Model-Version", "?")
    except urllib.error.HTTPError as e:
        if e.code in (400, 413):
            raise HTTPException(e.code, "Imagen no válida o demasiado grande") from None
        # No reenviar 401: la UI lo interpretaría como sesión vencida.
        raise HTTPException(502, f"El servicio de inferencia respondió {e.code}") from None
    except OSError:
        raise HTTPException(502, "No se pudo conectar con el servicio de inferencia") from None


@router.post("/inspect", status_code=201)
async def inspect(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Recibe los bytes de la imagen (JPEG o PNG) en el cuerpo. Estación PC10."""
    raw = await request.body()
    ext = "jpg" if raw[:3] == b"\xff\xd8\xff" else "png" if raw[:8] == b"\x89PNG\r\n\x1a\n" else None
    if not ext or len(raw) > MAX_BYTES:
        raise HTTPException(400, "Se requiere una imagen JPEG o PNG de hasta 10 MB")
    result, version = await run_in_threadpool(call_inference, raw)
    name = f"live/{uuid.uuid4().hex}.{ext}"
    (SEED_DIR / "images" / "live").mkdir(parents=True, exist_ok=True)
    (SEED_DIR / "images" / name).write_bytes(raw)
    boxes = [[x, y, x + w, y + h] for x, y, w, h in (d["bbox"] for d in result.get("detections", []))]
    defect = result["verdict"] == "DEFECTO"
    row = Inspection(
        station="PC10", ts=datetime.now(timezone.utc), serial=f"M980-{next_serial(db):06d}",
        verdict="DEFECT" if defect else "OK", defect_code="visible_fault" if defect else None,
        confidence=result["confidence"], bbox=boxes or None, image=name,
        image_w=result["image_size"][0], image_h=result["image_size"][1], source="cv",
        model=f"yolov8n {version}", latency_ms=round(result["inference_ms"]), operator_id=user.id)
    db.add(row)
    db.commit()
    db.refresh(row)
    out = serialize(row)
    broker.publish(out)
    return out
