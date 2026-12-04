"""Servidor central: reparte versiones a las máquinas de una estación."""
import hashlib
import json
import os
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import fleet

TOKEN = os.environ["FLEET_TOKEN"]
STATION = os.getenv("STATION", "PC10")
MODELS = Path(os.getenv("MODELS_DIR", "/models"))
STATE = Path(os.getenv("STATE_FILE", "/state/fleet.json"))
FILES = ("model.onnx", "model.json")
lock = threading.Lock()
state = json.loads(STATE.read_text()) if STATE.is_file() else fleet.new_state()
app = FastAPI(title="IMACASA - flota")


def auth(request: Request):
    if not secrets.compare_digest(request.headers.get("authorization", "").encode(), f"Bearer {TOKEN}".encode()):
        raise HTTPException(401, "Unauthorized")


def versions() -> list[str]:
    return sorted(d.name for d in MODELS.iterdir() if all((d / f).is_file() for f in FILES))


def save():
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2))


class Report(BaseModel):
    machine: str = Field(max_length=80)
    station: str
    version: str | None = None
    error: str = Field("", max_length=300)


class Release(BaseModel):
    action: str
    version: str | None = None


@app.post("/sync", dependencies=[Depends(auth)])
def sync(r: Report):
    if r.station != STATION:
        raise HTTPException(400, f"Este servidor atiende solo {STATION}")
    with lock:
        tier = fleet.register(state, r.machine)
        state["machines"][r.machine].update(version=r.version, error=r.error,
                                            seen=datetime.now(timezone.utc).isoformat())
        want = fleet.desired(state, tier)
        save()
    hashes = {f: hashlib.sha256((MODELS / want / f).read_bytes()).hexdigest() for f in FILES} if want else {}
    return {"version": want, "sha256": hashes, "tier": tier}


@app.get("/models/{version}/{name}", dependencies=[Depends(auth)])
def download(version: str, name: str):
    if version not in versions() or name not in FILES:
        raise HTTPException(404, "No existe")
    return FileResponse(MODELS / version / name)


@app.get("/fleet", dependencies=[Depends(auth)])
def get_fleet():
    return {**state, "available": versions()}


@app.post("/release", dependencies=[Depends(auth)])
def post_release(body: Release):
    if body.action in ("production", "canary") and body.version not in versions():
        raise HTTPException(404, "Versión no disponible")
    with lock:
        try:
            fleet.release(state, body.action, body.version)
        except ValueError as e:
            raise HTTPException(409, str(e)) from None
        save()
    return {k: state[k] for k in ("production", "canary", "previous")}
