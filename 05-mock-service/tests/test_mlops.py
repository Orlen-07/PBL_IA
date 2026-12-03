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
