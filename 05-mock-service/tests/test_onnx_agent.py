import hashlib
import json

import numpy as np
from PIL import Image

from app.agent import Agent
from app.detector import decode, letterbox


def test_letterbox_multiplos_de_32():
    x, r, left, top = letterbox(Image.new("RGB", (1600, 900)), 960)
    assert x.shape == (1, 3, 544, 960) and r == 0.6 and (left, top) == (0, 2)


def test_decode_nms_y_coordenadas_originales():
    out = np.zeros((1, 7, 3), dtype=np.float32)
    out[0, :4] = [[100, 101, 400], [102, 102, 200], [40, 40, 20], [40, 40, 20]]
    out[0, 5] = [0.9, 0.8, 0.6]  # clase 1
    boxes = decode(out, 0.5, 0, 2, (1600, 900), 0.7)
    assert [round(b[4], 1) for b in boxes] == [0.9, 0.6]
    assert [round(v) for v in boxes[0][:4]] == [160, 160, 240, 240] and boxes[0][5] == 1


def make_agent(tmp_path, hashes, swap, state):
    def fetch(url, token, payload=None):
        if payload is not None:
            return json.dumps({"version": "2.1.0", "sha256": hashes}).encode()
        return b"datos"

    return Agent("http://c", "t", "m1", "PC10", tmp_path, swap, lambda: state["v"], fetch)


def test_agente_aplica_version(tmp_path):
    good = hashlib.sha256(b"datos").hexdigest()
    state = {"v": "2.0.0"}
    a = make_agent(tmp_path, {"model.onnx": good, "model.json": good}, lambda p: state.update(v="2.1.0"), state)
    a.sync()
    assert state["v"] == "2.1.0" and a.error == ""


def test_agente_rechaza_hash_distinto(tmp_path):
    state, calls = {"v": "2.0.0"}, []
    a = make_agent(tmp_path, {"model.onnx": "x", "model.json": "x"}, calls.append, state)
    a.sync()
    a.sync()
    assert not calls and "SHA-256" in a.error and a.failed == "2.1.0"
