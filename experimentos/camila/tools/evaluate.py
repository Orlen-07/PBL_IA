"""Evaluación según la Adenda A (requiere numpy).

Uso:
  python tools/evaluate.py predicciones.json [--baseline otra.json] [--tau 0.3] [--out metrics.json]
                          [--coco-baseline coco.json]

--coco-baseline: detecciones del modelo COCO con score>=0.25; cualquier clase = DEFECTO
(imita el servicio actual). Se compara solo por vista.
--train-predictions: un JSON por pliegue con las predicciones sobre sus imágenes de
entrenamiento; mide la brecha entrenamiento vs fuera de pliegue (diagnóstico de sobreajuste).

Formato de predicciones (fuera de pliegue), una entrada por imagen no grupal, aunque esté vacía:
  {"<nombre.jpeg>": [{"label": "Falla", "score": 0.8, "bbox": [x, y, w, h]}, ...], ...}
bbox en píxeles, esquina superior izquierda (igual que la API). Generarlas con un umbral de
confianza muy bajo (p. ej. 0.001): el AP necesita la curva completa.

Sin --tau, tau se elige sobre estas mismas predicciones maximizando F2 de cajas de Falla.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_splits import EXCLUDED, ROOT, data_hash, read_manifest  # noqa: E402

CLASSES = ("Cuchilla", "Falla", "Mango")  # orden de ids en classes.txt
DEFECT = "Falla"
IOUS = np.linspace(0.5, 0.95, 10)
RECALL_POINTS = np.linspace(0, 1, 101)
SMALL_PX, SMALL_IMGSZ = 32, 640  # caja pequeña: sqrt(área) < 32 px a imgsz 640
PROXY_NOTE = "proxy, no equivale a piezas OK"
WARNINGS = [
    "Predicciones fuera de pliegue con solo 6 grupos: los IC 95% son amplios y poco estables.",
    "El IC trata los grupos como independientes y no incluye la variación por reentrenar.",
    "tau elegido sobre las mismas predicciones que se evalúan: resultado optimista.",
    "Sin piezas OK: no se calculan especificidad, MCC ni AUC a nivel pieza.",
    "Si la sensibilidad por pieza es 0 o 1, el bootstrap da un IC de ancho cero; no es certeza.",
    "El modelo final (todos los grupos) no tiene validación independiente.",
]


def load_ground_truth(manifest=None):
    """Imágenes no grupales: {nombre: {group, boxes: [(clase, xyxy en píxeles)]}}."""
    rows = read_manifest(manifest) if manifest else read_manifest()
    truth = {}
    for r in rows:
        if r["grupo_final"] == EXCLUDED:
            continue
        image = ROOT / r["ruta"]
        label = image.parent.parent / "labels" / (image.stem + ".txt")
        w, h = int(r["ancho"]), int(r["alto"])
        boxes = []
        for line in label.read_text(encoding="utf-8").splitlines():
            if line.strip():
                c, cx, cy, bw, bh = line.split()
                cx, cy, bw, bh = float(cx) * w, float(cy) * h, float(bw) * w, float(bh) * h
                boxes.append((CLASSES[int(c)],
                              (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2)))
        truth[image.name] = {"group": r["grupo_final"], "boxes": boxes,
                             "scale": SMALL_IMGSZ / max(w, h)}
    return truth, data_hash(rows)


def iou_matrix(a, b):
    a, b = np.asarray(a, float).reshape(-1, 4), np.asarray(b, float).reshape(-1, 4)
    lo = np.maximum(a[:, None, :2], b[None, :, :2])
    hi = np.minimum(a[:, None, 2:], b[None, :, 2:])
    inter = np.prod(np.clip(hi - lo, 0, None), axis=2)
    area = lambda x: np.prod(x[:, 2:] - x[:, :2], axis=1)
    union = area(a)[:, None] + area(b)[None, :] - inter
    return inter / np.maximum(union, 1e-12)


def match_image(preds, gts):
    """Emparejamiento voraz por score. Devuelve (scores, tp[n_pred, n_iou])."""
    preds = sorted(preds, key=lambda p: -p[0])
    scores = np.array([p[0] for p in preds], float)
    tp = np.zeros((len(preds), len(IOUS)), bool)
    if preds and gts:
        ious = iou_matrix([p[1] for p in preds], gts)
        for t, thr in enumerate(IOUS):
            used = np.zeros(len(gts), bool)
            for i in range(len(preds)):
                free = np.where(used, -1.0, ious[i])
                j = int(free.argmax())
                if free[j] >= thr - 1e-9:
                    used[j] = tp[i, t] = True
    return scores, tp


def matched_scores(preds, gts):
    """Por cada caja real, score de la predicción que la cubre (IoU 0.5), o -inf.

    El emparejamiento es voraz por score, así que filtrar luego por tau da el mismo resultado.
    """
    found = np.full(len(gts), -np.inf)
    if preds and gts:
        preds = sorted(preds, key=lambda p: -p[0])
        ious = iou_matrix([p[1] for p in preds], gts)
        for i, p in enumerate(preds):
            free = np.where(np.isneginf(found), ious[i], -1.0)
            j = int(free.argmax())
            if free[j] >= IOUS[0] - 1e-9:
                found[j] = p[0]
    return found


def prepare(truth, predictions):
    """Empareja una sola vez por imagen; el bootstrap solo remuestrea estos resultados."""
    missing, extra = set(truth) - set(predictions), set(predictions) - set(truth)
    if missing or extra:
        raise ValueError(f"faltan predicciones para {len(missing)} imágenes y sobran "
                         f"{len(extra)} (las grupales no se evalúan)")
    data = []
    for name in sorted(truth):
        item = {"group": truth[name]["group"], "classes": {}}
        for cls in CLASSES:
            gts = [box for c, box in truth[name]["boxes"] if c == cls]
            preds = []
            for p in predictions[name]:
                if p["label"] not in CLASSES:
                    raise ValueError(f"clase desconocida en predicciones: {p['label']!r}")
                if p["label"] == cls:
                    x, y, w, h = p["bbox"]
                    preds.append((float(p["score"]), (x, y, x + w, y + h)))
            scores, tp = match_image(preds, gts)
            item["classes"][cls] = (scores, tp, len(gts))
            if cls == DEFECT:
                side = np.array([np.sqrt((b[2] - b[0]) * (b[3] - b[1])) for b in gts], float)
                item["gt_small"] = side * truth[name].get("scale", 1.0) < SMALL_PX
                item["gt_score"] = matched_scores(preds, gts)
        data.append(item)
    return data


def pool(data, cls):
    scores = np.concatenate([d["classes"][cls][0] for d in data] or [np.empty(0)])
    tp = np.concatenate([d["classes"][cls][1] for d in data] or [np.empty((0, len(IOUS)), bool)])
    return scores, tp, sum(d["classes"][cls][2] for d in data)


def average_precision(scores, tp, n_gt):
    """AP interpolado en 101 puntos (estilo COCO), un valor por umbral de IoU."""
    if n_gt == 0:
        return np.full(len(IOUS), np.nan)
    if not len(scores):
        return np.zeros(len(IOUS))
    hits = np.cumsum(tp[np.argsort(-scores, kind="stable")], axis=0)
    precision = hits / np.arange(1, len(scores) + 1)[:, None]
    recall = hits / n_gt
    out = np.zeros(len(IOUS))
    for t in range(len(IOUS)):
        envelope = np.maximum.accumulate(precision[::-1, t])[::-1]
        idx = np.searchsorted(recall[:, t], RECALL_POINTS - 1e-12)
        out[t] = np.where(idx < len(scores), envelope[np.minimum(idx, len(scores) - 1)], 0).mean()
    return out


def precision_recall(scores, tp, n_gt, tau):
    keep = scores >= tau
    hits, n_pred = int(tp[keep, 0].sum()), int(keep.sum())
    precision = hits / n_pred if n_pred else np.nan
    recall = hits / n_gt if n_gt else np.nan
    f2 = 5 * hits / (4 * n_gt + n_pred) if n_gt + n_pred else np.nan
    return {"precision": precision, "recall": recall, "f2": f2,
            "tp": hits, "fp": n_pred - hits, "fn": n_gt - hits}


def select_tau(data):
    """tau que maximiza F2 de cajas de Falla (IoU 0.5). Empate: el menor (más recall)."""
    scores, tp, n_gt = pool(data, DEFECT)
    if not len(scores):
        raise ValueError("no hay predicciones de Falla: no se puede elegir tau")
    return float(max(np.unique(scores),
                     key=lambda t: (precision_recall(scores, tp, n_gt, t)["f2"], -t)))


def metrics(data, tau):
    out = {}
    for cls in CLASSES:
        scores, tp, n_gt = pool(data, cls)
        pr = precision_recall(scores, tp, n_gt, tau)
        ap = average_precision(scores, tp, n_gt)
        for key in ("precision", "recall", "f2"):
            out[f"{cls}.{key}"] = pr[key]
        out[f"{cls}.mAP50"] = ap[0]
        out[f"{cls}.mAP50_95"] = ap.mean()

    small = np.concatenate([d["gt_small"] for d in data])
    found = np.concatenate([d["gt_score"] for d in data]) >= tau
    for name, mask in (("Falla.recall_cajas_menores_32px", small),
                       ("Falla.recall_cajas_desde_32px", ~small)):
        out[name] = float(found[mask].mean()) if mask.any() else np.nan

    detected, detected_tp = {}, {}
    alarms, views = 0, 0
    for d in data:
        scores, tp, n_gt = d["classes"][DEFECT]
        above = scores >= tau
        g = d["group"]
        # Solo los grupos con defecto anotado cuentan para la sensibilidad.
        if n_gt:
            detected.setdefault(g, False)
            detected_tp.setdefault(g, False)
        else:
            views += 1
            alarms += bool(above.any())
    for d in data:
        scores, tp, _ = d["classes"][DEFECT]
        above = scores >= tau
        g = d["group"]
        if g in detected:
            detected[g] |= bool(above.any())
            detected_tp[g] |= bool(tp[above, 0].any())
    copies = {}
    for d in data:  # en el bootstrap un grupo repetido cuenta tantas veces como salió
        copies.setdefault(d["group"], set()).add(d.get("copy", 0))
    weight = np.array([len(copies[g]) for g in detected], float)
    for name, found in (("pieza.sensibilidad", detected),
                        ("pieza.sensibilidad_con_iou", detected_tp)):
        hits = np.array([found[g] for g in detected], float)
        out[name] = float((hits * weight).sum() / weight.sum()) if len(hits) else np.nan
    out["vista.falsas_alarmas_proxy"] = alarms / views if views else np.nan
    flagged = [bool((d["classes"][DEFECT][0] >= tau).any())
               for d in data if d["classes"][DEFECT][2]]
    out["vista.sensibilidad"] = float(np.mean(flagged)) if flagged else np.nan
    return out


def resamples(data, n_boot, seed):
    """Bootstrap por grupo (machete). Misma semilla = mismos remuestreos (comparación pareada)."""
    groups = {}
    for d in data:
        groups.setdefault(d["group"], []).append(d)
    names = sorted(groups)
    rng = np.random.default_rng(seed)
    for _ in range(n_boot):
        picks = rng.integers(0, len(names), len(names))
        yield [{**d, "copy": copy} for copy, i in enumerate(picks) for d in groups[names[i]]]


def interval(values):
    values = np.array([v for v in values if not np.isnan(v)])
    if not len(values):
        return [None, None]
    return [float(v) for v in np.percentile(values, [2.5, 97.5])]


def clean(value):
    return None if np.isnan(value) else float(value)


def recall_by_group(data, tau):
    """Recall de cajas Falla (IoU 0.5) por grupo, total y por tamaño de caja."""
    out = {}
    for group in sorted({d["group"] for d in data}):
        sub = [d for d in data if d["group"] == group]
        small = np.concatenate([d["gt_small"] for d in sub])
        found = np.concatenate([d["gt_score"] for d in sub]) >= tau
        out[group] = {name: {"aciertos": int(found[mask].sum()), "cajas": int(mask.sum()),
                             "recall": float(found[mask].mean()) if mask.any() else None}
                      for name, mask in (("total", np.ones(len(found), bool)),
                                         ("menores_32px", small), ("desde_32px", ~small))}
    return out


def view_flags(truth, predictions, tau, any_class):
    """Por imagen: ¿el modelo dice DEFECTO? y ¿hay caja Falla real?"""
    return [{"group": truth[n]["group"],
             "gt": any(c == DEFECT for c, _ in truth[n]["boxes"]),
             "flag": any(p["score"] >= tau and (any_class or p["label"] == DEFECT)
                         for p in predictions[n])}
            for n in sorted(truth)]


def view_metrics(data):
    pos = [d["flag"] for d in data if d["gt"]]
    neg = [d["flag"] for d in data if not d["gt"]]
    pieces = {}
    for d in data:
        if d["gt"]:
            key = (d["group"], d.get("copy", 0))
            pieces[key] = pieces.get(key, False) or d["flag"]
    mean = lambda v: float(np.mean(v)) if len(v) else np.nan
    return {"vista.sensibilidad": mean(pos), "vista.falsas_alarmas_proxy": mean(neg),
            "pieza.sensibilidad": mean(list(pieces.values()))}


def compare_views(truth, predictions, coco, tau, n_boot=2000, seed=0):
    """Modelo (solo Falla, tau) contra COCO (cualquier clase, 0.25), con bootstrap pareado."""
    if set(coco) != set(truth):
        raise ValueError("el baseline COCO debe cubrir exactamente las imágenes evaluadas")
    sides = {"modelo": view_flags(truth, predictions, tau, False),
             "coco": view_flags(truth, coco, 0.25, True)}
    point = {k: view_metrics(v) for k, v in sides.items()}
    boot = {k: [view_metrics(s) for s in resamples(v, n_boot, seed)] for k, v in sides.items()}
    out = {"tipo": "ilustrativa, por vista; COCO: cualquier clase con score>=0.25 = DEFECTO",
           "metricas": {}}
    for key in point["coco"]:
        out["metricas"][key] = {
            **{side: {"valor": clean(point[side][key]),
                      "ic95": interval([b[key] for b in boot[side]])} for side in sides},
            "diferencia": clean(point["modelo"][key] - point["coco"][key]),
            "ic95_diferencia": interval(
                [a[key] - b[key] for a, b in zip(boot["modelo"], boot["coco"])])}
    return out


def train_gap(truth, oof, train_predictions, tau):
    """Métricas por caja de cada pliegue en entrenamiento y fuera de pliegue, mismo tau.

    El pliegue retenido son las imágenes ausentes de sus predicciones de entrenamiento.
    Es solo un indicador de sobreajuste: no interviene en tau ni en ninguna elección.
    """
    keys = [f"{c}.{m}" for c in CLASSES for m in ("precision", "recall", "mAP50", "mAP50_95")]
    folds = []
    for preds in train_predictions:
        seen = {n: truth[n] for n in preds}
        held_out = {n: truth[n] for n in truth if n not in preds}
        sides = {"entrenamiento": metrics(prepare(seen, preds), tau),
                 "fuera_de_pliegue": metrics(
                     prepare(held_out, {n: oof[n] for n in held_out}), tau)}
        folds.append({"n_entrenamiento": len(seen), "n_retenidas": len(held_out),
                      **{s: {k: clean(m[k]) for k in keys} for s, m in sides.items()}})

    def average(side, key):
        values = [f[side][key] for f in folds if f[side][key] is not None]
        return float(np.mean(values)) if values else None

    mean = {}
    for key in keys:
        a, b = average("entrenamiento", key), average("fuera_de_pliegue", key)
        mean[key] = {"entrenamiento": a, "fuera_de_pliegue": b,
                     "brecha": None if a is None or b is None else a - b}
    return {"nota": "indicador de sobreajuste; no se usa para elegir nada",
            "tau": tau, "promedio_pliegues": mean, "pliegues": folds}


def evaluate(truth, predictions, baseline=None, tau=None, n_boot=2000, seed=0):
    data = prepare(truth, predictions)
    tau_selected = tau is None
    tau = select_tau(data) if tau_selected else tau
    point = metrics(data, tau)
    boot = [metrics(s, tau) for s in resamples(data, n_boot, seed)]
    result = {
        "tau": tau,
        "tau_origen": "máximo F2 de cajas de Falla fuera de pliegue (optimista)"
                      if tau_selected else "fijado por argumento",
        "n_imagenes": len(data),
        "n_grupos": len({d["group"] for d in data}),
        "bootstrap": {"n": n_boot, "semilla": seed, "unidad": "grupo"},
        "metricas": {k: {"valor": clean(v), "ic95": interval([b[k] for b in boot])}
                     for k, v in point.items()},
        "conteos_cajas": {},
        "recall_falla_por_grupo": recall_by_group(data, tau),
        "nota_proxy": PROXY_NOTE,
        "advertencias": WARNINGS,
    }
    for cls in CLASSES:
        pr = precision_recall(*pool(data, cls), tau)
        result["conteos_cajas"][cls] = {k: pr[k] for k in ("tp", "fp", "fn")}
    if baseline is not None:
        other = prepare(truth, baseline)
        # La línea base usa su propio tau, elegido con el mismo criterio.
        has_defect = any(len(d["classes"][DEFECT][0]) for d in other)
        other_tau = select_tau(other) if has_defect else tau
        base = metrics(other, other_tau)
        base_boot = [metrics(s, other_tau) for s in resamples(other, n_boot, seed)]
        result["comparacion"] = {
            "tipo": "descriptiva: modelo menos línea base, bootstrap pareado por grupo",
            "tau_baseline": other_tau,
            "metricas": {k: {"baseline": clean(base[k]),
                             "diferencia": clean(point[k] - base[k]),
                             "ic95_diferencia": interval(
                                 [a[k] - b[k] for a, b in zip(boot, base_boot)])}
                         for k in point},
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("predictions", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--coco-baseline", type=Path)
    parser.add_argument("--train-predictions", type=Path, nargs="+")
    parser.add_argument("--tau", type=float)
    parser.add_argument("--bootstrap", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    truth, manifest_hash = load_ground_truth()
    load = lambda p: json.loads(p.read_text(encoding="utf-8"))
    result = evaluate(truth, load(args.predictions),
                      load(args.baseline) if args.baseline else None,
                      args.tau, args.bootstrap, args.seed)
    if args.coco_baseline:
        result["baseline_coco"] = compare_views(truth, load(args.predictions),
                                                load(args.coco_baseline), result["tau"],
                                                args.bootstrap, args.seed)
    if args.train_predictions:
        result["sobreajuste"] = train_gap(truth, load(args.predictions),
                                          [load(p) for p in args.train_predictions],
                                          result["tau"])
    result["data_hash"] = manifest_hash
    text = json.dumps(result, indent=1, ensure_ascii=False)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
