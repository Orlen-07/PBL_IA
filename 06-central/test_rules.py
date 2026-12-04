import rules

M = {"test_set": "g1", "recall": 0.9, "box_recall": 0.6, "p95_ms": 200, "peak_mem_mb": 400}


def test_compuerta():
    assert rules.gate(M, M, 1000, 1024) == []
    assert rules.gate(M, None, 1000, 1024)
    bad = {**M, "recall": 0.8, "p95_ms": 2000, "test_set": "g2"}
    assert len(rules.gate(M, bad, 1000, 1024)) == 3


def row(n, defects, ms=100):
    return {"n": n, "defects": defects, "sum_defect_score": defects * 0.7, "sum_ms": n * ms}


def test_anomalias_exigen_muestra_minima():
    prod = rules.summary([row(100, 60)])
    assert rules.anomalies(rules.summary([row(10, 0)]), prod, 30) == []
    assert rules.anomalies(rules.summary([row(30, 0)]), prod, 30)
    assert rules.anomalies(rules.summary([row(30, 18)]), prod, 30) == []
    assert rules.anomalies(rules.summary([row(30, 18, 300)]), prod, 30)
