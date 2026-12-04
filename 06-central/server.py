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
import rules
import simulate

TOKEN = os.environ["FLEET_TOKEN"]
STATION = os.getenv("STATION", "PC10")
MODELS = Path(os.getenv("MODELS_DIR", "/models"))
STATE = Path(os.getenv("STATE_FILE", "/state/fleet.json"))
FILES = ("model.onnx", "model.json")
MIN_SAMPLES = int(os.getenv("MIN_SAMPLES", "30"))
MAX_P95_MS = float(os.getenv("MAX_P95_MS", "1000"))
MAX_MEM_MB = float(os.getenv("MAX_MEM_MB", "1024"))
lock = threading.Lock()
sim = {"running": False, "done": 0, "total": 0, "failed": 0, "error": ""}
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


def metrics(version: str | None) -> dict | None:
    """metrics.json solo vale si se midió exactamente el model.onnx que hay ahora."""
    path = MODELS / str(version) / "metrics.json"
    if not version or not path.is_file():
        return None
    data = json.loads(path.read_text())
    sha = hashlib.sha256((MODELS / version / "model.onnx").read_bytes()).hexdigest()
    return data if data.get("model_sha256") == sha else None


def event(text: str) -> None:
    print("EVENTO:", text, flush=True)
    state.setdefault("events", []).append(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {text}")


def group(tier: str) -> dict:
    window = state.get("window", {})
    return rules.summary([window[k] for k, m in state["machines"].items() if m["tier"] == tier and k in window])


def watch() -> None:
    """Revierte el canario si falla al cargar o se desvía del grupo de producción."""
    if not state["canary"]:
        return
    why = [m["error"] for m in state["machines"].values()
           if m["tier"] == "canary" and m.get("error", "").startswith(state["canary"] + ":")]
    why = why or rules.anomalies(group("canary"), group("production"), MIN_SAMPLES)
    if why:
        event(f"ROLLBACK AUTOMÁTICO de {state['canary']}: " + "; ".join(why))
        fleet.release(state, "rollback")


class Report(BaseModel):
    machine: str = Field(max_length=80)
    station: str
    version: str | None = None
    error: str = Field("", max_length=300)
    telemetry: dict[str, dict[str, float]] = {}


class Release(BaseModel):
    action: str
    version: str | None = None
    force: bool = False


@app.post("/sync", dependencies=[Depends(auth)])
def sync(r: Report):
    if r.station != STATION:
        raise HTTPException(400, f"Este servidor atiende solo {STATION}")
    with lock:
        tier = fleet.register(state, r.machine)
        state["machines"][r.machine].update(version=r.version, error=r.error,
                                            seen=datetime.now(timezone.utc).isoformat())
        new = r.telemetry.get(fleet.desired(state, tier))  # solo cuenta la versión que le corresponde
        if new:
            row = state.setdefault("window", {}).setdefault(r.machine, {})
            for k, v in new.items():
                row[k] = row.get(k, 0) + v
        watch()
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
    status = {v: "Production" if v == state["production"] else "Canary" if v == state["canary"]
              else "Archived" if v == state["previous"] else "Staging" for v in versions()}
    measured = {v: metrics(v) for v in versions()}
    gates = {v: rules.gate(measured.get(state["production"]), measured[v], MAX_P95_MS, MAX_MEM_MB)
             for v in measured if v != state["production"]}
    names = {v: json.loads((MODELS / v / "model.json").read_text()).get("model", v) for v in measured}
    return {**state, "available": versions(), "status": status, "metrics": measured, "gates": gates,
            "names": names, "sim": dict(sim), "min_samples": MIN_SAMPLES,
            "groups": {t: group(t) for t in ("canary", "production")}}


@app.post("/release", dependencies=[Depends(auth)])
def post_release(body: Release):
    if body.action in ("production", "canary") and body.version not in versions():
        raise HTTPException(404, "Versión no disponible")
    with lock:
        if body.action == "canary":
            why = rules.gate(metrics(state["production"]), metrics(body.version), MAX_P95_MS, MAX_MEM_MB)
            if why and not body.force:
                event(f"COMPUERTA rechaza {body.version}: " + "; ".join(why))
                save()
                raise HTTPException(409, "Compuerta: " + "; ".join(why))
            if why:
                event(f"COMPUERTA OMITIDA a mano para {body.version}")
        try:
            fleet.release(state, body.action, body.version)
        except ValueError as e:
            raise HTTPException(409, str(e)) from None
        state["window"] = {}  # cada cambio abre una ventana de comparación nueva
        event(f"{body.action} {body.version or ''}".strip())
        save()
    return {k: state[k] for k in ("production", "canary", "previous")}


def run_simulation():
    try:
        simulate.run(TOKEN, 35, lambda done, total, failed: sim.update(done=done, total=total, failed=failed))
    except Exception as e:
        sim["error"] = str(e)[:200]
    finally:
        sim["running"] = False


@app.post("/simulate", dependencies=[Depends(auth)])
def start_simulation():
    with lock:
        if sim["running"]:
            raise HTTPException(409, "Ya hay una simulación en curso")
        sim.update(running=True, done=0, total=35, failed=0, error="")
    threading.Thread(target=run_simulation, daemon=True).start()
    return {"started": True}


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(Path(__file__).parent / "dashboard.html")
