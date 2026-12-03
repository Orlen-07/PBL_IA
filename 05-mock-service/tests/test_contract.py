"""Pruebas del contrato de la API (no necesitan el modelo real)."""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app.main as m

BASIC = ("u", "p")


class FakeDetector:
    def predict(self, img):
        return "DEFECTO", 0.91, [{"bbox": [1, 2, 3, 4], "score": 0.91, "label": "Falla"}], 0.91


@pytest.fixture(autouse=True)
def cfg(monkeypatch, tmp_path):
    monkeypatch.setattr(m, "LOG_DIR", tmp_path)
    monkeypatch.setattr(m, "API_USER", "u")
    monkeypatch.setattr(m, "API_PASS", "p")
    monkeypatch.setattr(m, "INFO_TOKEN", "tok")
    monkeypatch.setattr(m, "get_detector", lambda: FakeDetector())


client = TestClient(m.app)


def png():
    b = io.BytesIO()
    Image.new("RGB", (40, 20)).save(b, "PNG")
    return {"file": ("x.png", b.getvalue(), "image/png")}


def test_health_publico():
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_info_requiere_auth():
    assert client.get("/info").status_code == 401
    assert client.get("/info", auth=("u", "mal")).status_code == 401


def test_info_basic_y_bearer():
    for kw in ({"auth": BASIC}, {"headers": {"Authorization": "Bearer tok"}}):
        r = client.get("/info", **kw)
        assert r.status_code == 200
        assert {"team", "station", "version", "mode", "model", "timestamp"} <= r.json().keys()


def test_predict_sin_auth():
    assert client.post("/predict", files=png()).status_code == 401


def test_predict_modo_a(monkeypatch):
    monkeypatch.setattr(m, "MODE", "a")
    d = client.post("/predict", files=png(), auth=BASIC).json()
    assert d["verdict"] in ("OK", "DEFECTO") and 0 <= d["confidence"] <= 1
    assert d["mode"] == "a" and d["image_size"] == [40, 20] and "inference_ms" in d
    assert "detections" not in d


def test_predict_modo_b_sin_label(monkeypatch):
    monkeypatch.setattr(m, "MODE", "b")
    det = client.post("/predict", files=png(), auth=BASIC).json()["detections"][0]
    assert det["bbox"] == [1, 2, 3, 4] and "label" not in det


def test_predict_modo_c_con_label(monkeypatch):
    monkeypatch.setattr(m, "MODE", "c")
    det = client.post("/predict", files=png(), auth=BASIC).json()["detections"][0]
    assert det["label"] == "Falla"


def test_predict_archivo_invalido():
    r = client.post("/predict", files={"file": ("x.txt", b"hola", "text/plain")}, auth=BASIC)
    assert r.status_code == 400


def test_cabeceras_y_feedback():
    r = client.post("/predict", files=png(), auth=BASIC)
    rid = r.headers["x-request-id"]
    ok = client.post("/feedback", json={"request_id": rid, "true_verdict": "OK"}, auth=BASIC)
    assert ok.status_code == 201
    s = client.get("/stats", auth=BASIC).json()
    assert s["n"] == 1 and s["feedback_disagreements"] == 1


def test_feedback_desconocido():
    r = client.post("/feedback", json={"request_id": "0" * 32, "true_verdict": "OK"}, auth=BASIC)
    assert r.status_code == 404


def test_history_requiere_auth():
    assert client.get("/history").status_code == 401


def test_history_une_predicciones_y_qa():
    assert client.get("/history", auth=BASIC).json() == {"total": 0, "items": []}
    ids = [client.post("/predict", files=png(), auth=BASIC).headers["x-request-id"] for _ in range(3)]
    client.post("/feedback", json={"request_id": ids[1], "true_verdict": "OK"}, auth=BASIC)
    d = client.get("/history", auth=BASIC).json()
    assert d["total"] == 3 and [i["request_id"] for i in d["items"]] == ids
    assert [i["qa"] for i in d["items"]] == [None, "OK", None]
    assert d["items"][0]["n_detections"] == 1 and "image_sha256" not in d["items"][0]
    assert [i["request_id"] for i in client.get("/history?limit=1", auth=BASIC).json()["items"]] == ids[-1:]
