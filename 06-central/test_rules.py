import rules

M = {"test_set": "g1", "recall": 0.9, "box_recall": 0.6, "fpr": 0.1, "p95_ms": 200, "peak_mem_mb": 400}


def test_compuerta():
    assert rules.gate(M, M, 1000, 1024) == []
    assert rules.gate(M, None, 1000, 1024)
    bad = {**M, "recall": 0.8, "p95_ms": 2000, "test_set": "g2"}
    assert len(rules.gate(M, bad, 1000, 1024)) == 3


def test_compuerta_falsas_alarmas():
    assert rules.gate(M, {**M, "fpr": 0.20}, 1000, 1024) == []                 # en el tope: pasa
    assert rules.gate(M, {**M, "fpr": 0.35}, 1000, 1024)                       # sobre el tope: rechaza
    assert rules.gate({**M, "fpr": 0.30}, {**M, "fpr": 0.30}, 1000, 1024) == []  # no peor que el actual
    assert rules.gate({**M, "fpr": 0.30}, {**M, "fpr": 0.31}, 1000, 1024)
    sin_fpr = {k: v for k, v in M.items() if k != "fpr"}
    assert rules.gate(M, sin_fpr, 1000, 1024)                                  # métricas viejas: se pide re-medir


def row(n, defects, ms=100):
    return {"n": n, "defects": defects, "sum_defect_score": defects * 0.7, "sum_ms": n * ms}


def test_anomalias_exigen_muestra_minima():
    prod = rules.summary([row(100, 60)])
    assert rules.anomalies(rules.summary([row(10, 0)]), prod, 30) == []
    assert rules.anomalies(rules.summary([row(30, 0)]), prod, 30)
    assert rules.anomalies(rules.summary([row(30, 18)]), prod, 30) == []
    assert rules.anomalies(rules.summary([row(30, 18, 300)]), prod, 30)
