from scripts.drift import psi
from scripts.gate import evaluate

CHAMP = {"test_set": "t1", "recall": 0.86, "fpr": 0.21, "map50_falla": 0.46}


def test_compuerta_acepta_mejora():
    assert evaluate(CHAMP, {"test_set": "t1", "recall": 0.93, "fpr": 0.15, "map50_falla": 0.55}) == []


def test_compuerta_rechaza():
    assert evaluate(CHAMP, {"test_set": "t2", "recall": 0.80, "fpr": 0.50, "map50_falla": 0.10})


def test_drift():
    base = [0.01, 0.02, 0.8, 0.9] * 20
    assert psi(base, base) < 0.01
    assert psi(base, [0.3] * 80) > 0.2


def _dataset(root, label=b"1 0.5 0.5 0.1 0.1\n"):
    (root / "images").mkdir(parents=True)
    (root / "labels").mkdir()
    (root / "images" / "a.jpg").write_bytes(b"foto-a")
    (root / "images" / "b.jpg").write_bytes(b"foto-b")
    (root / "labels" / "a.txt").write_bytes(label)
    (root / "classes.txt").write_text("Cuchilla\nFalla\nMango\n")
    return root


def test_version_de_datos_por_contenido(tmp_path):
    from scripts.data_version import data_version

    v1, info = data_version(_dataset(tmp_path / "d1"))
    assert v1.startswith("ds-") and len(v1) == 15
    assert info == {"images": 2, "labels": 1, "sin_etiqueta": 1, "etiqueta_sin_foto": 0}
    assert data_version(_dataset(tmp_path / "d2"))[0] == v1  # mismo contenido, mismo hash
    assert data_version(_dataset(tmp_path / "d3", b"1 0.5 0.5 0.1 0.1\r\n"))[0] == v1  # CRLF no cambia
    assert data_version(_dataset(tmp_path / "d4", b"1 0.5 0.5 0.2 0.1\n"))[0] != v1  # otra caja
    (tmp_path / "d1" / "images" / "a.jpg").write_bytes(b"foto-a-editada")
    assert data_version(tmp_path / "d1")[0] != v1  # otra foto
