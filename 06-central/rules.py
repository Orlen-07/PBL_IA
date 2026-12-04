"""Compuerta de calidad (antes del canario) y vigilancia del canario (después)."""

MAX_FPR = 0.20  # mismo tope de falsas alarmas que 05-mock-service/scripts/gate.py


def gate(production: dict | None, candidate: dict | None, max_p95_ms: float, max_mem_mb: float) -> list[str]:
    """Motivos de rechazo; lista vacía = puede pasar a canario."""
    if not production or not candidate:
        return ["falta metrics.json (ejecutar evaluate_package.py)"]
    why = []
    if production["test_set"] != candidate["test_set"]:
        why.append("se midieron con conjuntos de prueba distintos")
    if candidate["recall"] < production["recall"]:
        why.append(f"recall por foto {candidate['recall']:.3f} < {production['recall']:.3f}")
    if candidate["box_recall"] < production["box_recall"] - 0.02:
        why.append(f"recall de cajas {candidate['box_recall']:.3f} < {production['box_recall']:.3f} - 0.02")
    cand_fpr, prod_fpr = candidate.get("fpr"), production.get("fpr")
    if cand_fpr is None or prod_fpr is None:
        why.append("falta fpr en metrics.json (volver a ejecutar evaluate_package.py)")
    elif cand_fpr > max(MAX_FPR, prod_fpr):
        why.append(f"falsas alarmas {cand_fpr:.3f} > {max(MAX_FPR, prod_fpr):.3f}")
    if candidate["p95_ms"] > max_p95_ms:
        why.append(f"latencia p95 {candidate['p95_ms']:.0f} ms > {max_p95_ms:.0f}")
    if candidate["peak_mem_mb"] > max_mem_mb:
        why.append(f"memoria {candidate['peak_mem_mb']:.0f} MB > {max_mem_mb:.0f}")
    return why


def summary(rows: list[dict]) -> dict:
    n = sum(r["n"] for r in rows)
    d = sum(r["defects"] for r in rows)
    return {"n": n, "defect_rate": d / n if n else 0.0,
            "defect_score": sum(r["sum_defect_score"] for r in rows) / d if d else None,
            "mean_ms": sum(r["sum_ms"] for r in rows) / n if n else 0.0}


def anomalies(canary: dict, production: dict, min_samples: int) -> list[str]:
    """Compara grupos solo cuando ambos tienen suficientes piezas."""
    if canary["n"] < min_samples or production["n"] < min_samples:
        return []
    why = []
    if abs(canary["defect_rate"] - production["defect_rate"]) > 0.20:
        why.append(f"tasa de rechazo {canary['defect_rate']:.0%} contra {production['defect_rate']:.0%}")
    if canary["mean_ms"] > 1.5 * production["mean_ms"]:
        why.append(f"inferencia {canary['mean_ms']:.0f} ms contra {production['mean_ms']:.0f} ms")
    a, b = canary["defect_score"], production["defect_score"]
    if a is not None and b is not None and b - a > 0.15:
        why.append(f"confianza media {a:.2f} contra {b:.2f}")
    return why
