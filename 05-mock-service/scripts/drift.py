"""Drift de confianza (PSI) entre una referencia y la bitácora de producción.

Uso: python scripts/drift.py referencia.jsonl actual.jsonl   (PSI > 0.2 => revisar y considerar reentrenar)
La referencia son las primeras semanas de piloto, no las puntuaciones de validación.
"""
import json
import math
import sys
from pathlib import Path

EDGES = [0.0, 0.05, 0.10, 0.25, 0.50, 0.75, 1.01]


def hist(scores):
    counts = [sum(lo <= s < hi for s in scores) for lo, hi in zip(EDGES, EDGES[1:], strict=False)]
    return [(c + 0.5) / (len(scores) + 0.5 * len(counts)) for c in counts]


def psi(reference, current):
    return sum((c - r) * math.log(c / r) for r, c in zip(hist(reference), hist(current), strict=True))


def scores(path):
    return [json.loads(x)["top_score"] for x in Path(path).read_text(encoding="utf-8").splitlines() if x]


if __name__ == "__main__":
    value = psi(scores(sys.argv[1]), scores(sys.argv[2]))
    print(f"PSI={value:.3f}", "DRIFT" if value > 0.2 else "estable")
