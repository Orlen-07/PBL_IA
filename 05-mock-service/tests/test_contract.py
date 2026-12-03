"""Pruebas del contrato de la API con detector falso; una prueba final usa el modelo real."""
import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app.main as m
from app.detector import Detector, Result, decide

BASIC = ("u", "p")
ROOT = Path(__file__).resolve().parents[2]
CALIBRATION = {"a": 5.0, "b": 0.0}


class FakeDetector:
    """Salida cruda fija del modelo; la regla D5 es la real."""

    def __init__(self, raw):
        self.raw, self.seen = raw, None

    def predict(self, img):
        self.seen = img
        verdict, conf, found, top = decide(self.raw, ["falla"], 0.0132, CALIBRATION)
        return Result(verdict, conf, found, 12.34, top)


PARTS = [([0, 0, 9, 9], 0.99, "Cuchilla"), ([1, 1, 5, 5], 0.98, "Mango")]
DEFECT = PARTS + [([1, 2, 3, 4], 0.4, "Falla"), ([5, 5, 2, 2], 0.001, "Falla")]


@pytest.fixture(autouse=True)
def cfg(monkeypatch, tmp_path):
    for name, value in (("API_USER", "u"), ("API_PASS", "p"), ("INFO_TOKEN", "tok"),
                        ("MODE", "b"), ("LOG_PATH", tmp_path / "predictions.jsonl")):
        monkeypatch.setattr(m, name, value)
    use(monkeypatch, FakeDetector(DEFECT))


def use(monkeypatch, detector):
    monkeypatch.setattr(m, "get_detector", lambda: detector)
    return detector


client = TestClient(m.app)  # sin `with`: no se ejecuta el lifespan ni se carga el modelo


def upload(data=None, name="x.png", kind="image/png"):
    if data is None:
        b = io.BytesIO()
        Image.new("RGB", (40, 20)).save(b, "PNG")
        data = b.getvalue()
    return {"file": (name, data, kind)}


def predict(files=None, **kw):
    return client.post("/predict", files=files or upload(), **(kw or {"auth": BASIC}))


def test_health_publico():
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


@pytest.mark.parametrize("kw", [{"auth": BASIC}, {"headers": {"Authorization": "Bearer tok"}}])
def test_auth_basic_y_bearer(kw):
    assert client.get("/info", **kw).status_code == 200
    assert predict(**kw).status_code == 200


@pytest.mark.parametrize("kw", [{}, {"auth": ("u", "mal")}, {"auth": ("mal", "p")},
                                {"headers": {"Authorization": "Bearer mal"}}])
def test_sin_credenciales_o_incorrectas(kw):
    assert client.get("/info", **kw).status_code == 401
    assert client.post("/predict", files=upload(), **kw).status_code == 401


def test_info_campos():
    d = client.get("/info", auth=BASIC).json()
    assert {"team", "station", "version", "mode", "model", "timestamp", "model_loaded",
            "model_version", "data_hash", "ultralytics"} <= d.keys()
    assert d["model_loaded"] is True and d["mode"] == "b"


def test_predict_contrato_modo_b():
    d = predict().json()
    assert set(d) == {"verdict", "confidence", "mode", "detections", "image_size", "inference_ms"}
    assert d["verdict"] == "DEFECTO" and d["mode"] == "b" and d["image_size"] == [40, 20]
    assert d["confidence"] == pytest.approx(1 / (1 + 2.718281828 ** -2.0), abs=1e-4)
    assert d["inference_ms"] == 12.3
    # solo la Falla sobre tau, con score crudo y sin label
    assert d["detections"] == [{"bbox": [1, 2, 3, 4], "score": 0.4}]


def test_predict_modo_a_sin_detections(monkeypatch):
    monkeypatch.setattr(m, "MODE", "a")
    assert "detections" not in predict().json()


def test_predict_modo_c_con_label(monkeypatch):
    monkeypatch.setattr(m, "MODE", "c")
    assert predict().json()["detections"][0]["label"] == "Falla"


def test_partes_sin_falla_es_ok(monkeypatch):
    use(monkeypatch, FakeDetector(PARTS))
    d = predict().json()
    assert d["verdict"] == "OK" and d["detections"] == []
    assert d["confidence"] == 0.5  # 1 - p con score máximo 0 y b = 0


def test_regla_d5_umbral_y_sin_calibracion():
    at = lambda s: decide([([0, 0, 1, 1], s, "FALLA")], ["Falla"], 0.5)
    assert at(0.5)[:2] == ("DEFECTO", 0.5)
    assert at(0.4)[:2] == ("OK", 0.6)


def test_orientacion_exif(monkeypatch):
    fake = use(monkeypatch, FakeDetector(PARTS))
    image, exif, b = Image.new("RGB", (40, 20)), Image.Exif(), io.BytesIO()
    exif[274] = 6  # girar 90 grados
    image.save(b, "JPEG", exif=exif)
    d = predict(upload(b.getvalue(), "x.jpg", "image/jpeg")).json()
    assert d["image_size"] == [20, 40] and fake.seen.size == (20, 40)


@pytest.mark.parametrize("data, kind", [(b"hola", "text/plain"), (b"hola", "image/png"),
                                        (b"\xff\xd8\xff\xe0roto", "image/jpeg"),
                                        (b"", "image/jpeg")])
def test_archivo_invalido(data, kind):
    r = predict(upload(data, kind=kind))
    assert r.status_code == 400 and "detail" in r.json()


def test_imagen_truncada():
    b = io.BytesIO()
    Image.effect_noise((200, 200), 50).convert("RGB").save(b, "JPEG")
    assert predict(upload(b.getvalue()[:500], kind="image/jpeg")).status_code == 400


def test_mayor_de_10_mb():
    assert predict(upload(b"0" * (m.MAX_BYTES + 1))).status_code == 413


def test_sin_archivo():
    assert client.post("/predict", auth=BASIC).status_code == 422


def test_sin_modelo_503(monkeypatch):
    use(monkeypatch, None)
    assert predict().status_code == 503
    assert client.get("/health").status_code == 200
    assert client.get("/info", auth=BASIC).json()["model_loaded"] is False


def test_pesos_ausentes_no_tumban_el_arranque(monkeypatch):
    monkeypatch.setattr(m, "MODEL_NAME", "no/existe.pt")
    assert m.load_detector() is None


def test_registro_de_prediccion():
    predict()
    line = json.loads(m.LOG_PATH.read_text(encoding="utf-8"))
    assert set(line) == {"timestamp", "model_version", "data_hash", "verdict", "confidence",
                         "max_score", "n_boxes", "inference_ms"}
    assert line["max_score"] == 0.4 and line["n_boxes"] == 1


WEIGHTS = ROOT / "models/v0.2/best.pt"


@pytest.mark.skipif(not WEIGHTS.is_file(), reason="sin pesos")
def test_modelo_real_sobre_muestras(monkeypatch):
    pytest.importorskip("ultralytics")
    detector = Detector(WEIGHTS)
    detector.load()
    use(monkeypatch, detector)
    expected = {"01_falla_detectada.jpg": "DEFECTO", "02_vista_sin_falla_ok.jpg": "OK",
                "03_falla_no_detectada.jpg": "DEFECTO", "04_falsa_alarma.jpg": "DEFECTO"}
    for name, verdict in expected.items():
        data = (ROOT / "tests/samples" / name).read_bytes()
        d = predict(upload(data, name, "image/jpeg")).json()
        assert d["verdict"] == verdict, name
        assert 0 <= d["confidence"] <= 1 and d["inference_ms"] > 0
        assert bool(d["detections"]) == (verdict == "DEFECTO")
        width, height = d["image_size"]
        for det in d["detections"]:
            x, y, w, h = det["bbox"]
            assert 0 <= x <= x + w <= width + 1 and 0 <= y <= y + h <= height + 1
