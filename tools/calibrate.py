"""Platt: regresión logística sobre el score máximo de Falla por vista (fuera de pliegue).

Uso: python tools/calibrate.py runs/freeze0/oof_predictions.json models/v0.2/calibration.json
Etiqueta: la vista tiene al menos una caja Falla anotada. Sin regularización (numpy, Newton).
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import DEFECT, load_ground_truth  # noqa: E402


def fit(x, y, steps=100):
    X = np.column_stack([x, np.ones_like(x)])
    w = np.zeros(2)
    for _ in range(steps):
        p = 1 / (1 + np.exp(-X @ w))
        step = np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X, X.T @ (y - p))
        w += step
        if np.abs(step).max() < 1e-10:
            return w
    raise RuntimeError("la regresión logística no convergió")


def main(predictions, out):
    truth, digest = load_ground_truth()
    preds = json.loads(Path(predictions).read_text(encoding="utf-8"))
    names = sorted(truth)
    x = np.array([max((p["score"] for p in preds[n] if p["label"] == DEFECT), default=0.0)
                  for n in names])
    y = np.array([any(c == DEFECT for c, _ in truth[n]["boxes"]) for n in names], float)
    a, b = fit(x, y)
    p = 1 / (1 + np.exp(-(a * x + b)))
    result = {"metodo": "platt", "entrada": "score maximo de Falla por vista",
              "formula": "p = 1 / (1 + exp(-(a * score + b)))", "a": float(a), "b": float(b),
              "n_vistas": len(names), "n_con_falla": int(y.sum()),
              "brier": float(np.mean((p - y) ** 2)),
              "brier_proporcion_constante": float(y.mean() * (1 - y.mean())),
              "data_hash": digest}
    Path(out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
