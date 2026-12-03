"""P5 acotado (D9): búsqueda aleatoria, confirmación en otra partición y curva de aprendizaje.

Uso (venv de entrenamiento):
  python tools/hpo.py search    # requiere runs/base y runs/freeze0 ya entrenados
  python tools/hpo.py curve     # después de search
Objetivo: mAP@0.5 de Falla fuera de pliegue. El resultado es optimista (no hay test).
Se puede relanzar: las configuraciones ya terminadas se reutilizan.
"""
import argparse
import csv
import gc
import itertools
import json
import random
import statistics
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate as ev  # noqa: E402
import train_cv as tc  # noqa: E402
from make_splits import EXCLUDED, K, assign_folds, pairings, read_manifest  # noqa: E402

HPO = tc.RUNS / "hpo"
SPACE = {"model": ("yolo11n", "yolo11s"), "freeze": (0, 10), "imgsz": (640, 960),
         "lr0": (0.0005, 0.001), "epochs": (40, 100)}
BASE = {"model": "yolo11n", "freeze": 10, "imgsz": 640, "lr0": 0.001, "epochs": 100}
FREEZE0 = {**BASE, "freeze": 0, "lr0": 0.0005}
MAX_CONFIGS, MAX_SECONDS, SEED = 12, 2 * 3600, 0
CURVE_SECONDS = 20 * 60


def sample_configs():
    every = [dict(zip(SPACE, values)) for values in itertools.product(*SPACE.values())]
    remaining = [c for c in every if c not in (BASE, FREEZE0)]
    new = random.Random(SEED).sample(remaining, MAX_CONFIGS - 2)
    return [("base", BASE), ("freeze0", FREEZE0)] + [(f"hpo/c{i:02}", c) for i, c in enumerate(new, 3)]


def alternative_groups():
    """Entre las particiones sin ningún par de la original, la de cajas más equilibradas."""
    rows = read_manifest()
    boxes, images = {}, {}
    for r in rows:
        g = r["grupo_final"]
        if g != EXCLUDED:
            boxes[g] = boxes.get(g, 0) + int(r["n_cajas_falla"])
            images[g] = images.get(g, 0) + 1
    original = {frozenset(f) for f in assign_folds(rows)}
    spread = lambda v: max(v) - min(v)
    options = [p for p in pairings(sorted(boxes)) if not original & {frozenset(f) for f in p}]
    best = min(options, key=lambda p: (spread([sum(boxes[g] for g in f) for f in p]),
                                       spread([sum(images[g] for g in f) for f in p]), p))
    assert len(best) == K
    return [list(f) for f in best]


def images_by_group():
    out = {}
    for r in read_manifest():
        if r["grupo_final"] != EXCLUDED:
            out.setdefault(r["grupo_final"], []).append(tc.YOLO_DIR / "images" / Path(r["ruta"]).name)
    return out


def score(truth, oof):
    data = ev.prepare(truth, oof)
    tau = ev.select_tau(data)
    m = ev.metrics(data, tau)
    return {"tau": tau, "mAP50": float(m["Falla.mAP50"]), "recall": float(m["Falla.recall"]),
            "precision": float(m["Falla.precision"]),
            "proxy": float(m["vista.falsas_alarmas_proxy"])}


def latency(tag, cfg, images):
    """Mediana de preproceso + inferencia + NMS por imagen, en GPU y en la CPU de este equipo."""
    from ultralytics import YOLO

    out = {}
    for device in (0, "cpu"):
        model = YOLO(str(tc.RUNS / tag / "fold0/weights/last.pt"))
        times = []
        for path in images[:21]:
            r = model.predict(str(path), imgsz=cfg["imgsz"], conf=0.001, device=device, verbose=False)[0]
            times.append(sum(r.speed.values()))
        out["ms_gpu" if device == 0 else "ms_cpu"] = round(statistics.median(times[1:]), 1)
    return out


def registered(tag):
    """Tiempo total y menor batch realmente usado en los pliegues (última corrida de cada uno)."""
    with open(tc.RUNS / "registry.csv", encoding="utf-8") as f:
        last = {r["corrida"]: r for r in csv.DictReader(f)}
    rows = [last[f"{tag}/fold{i}"] for i in range(K)]
    return {"segundos": round(sum(float(r["segundos"]) for r in rows), 1),
            "batch": min(json.loads(r["hiperparametros"])["batch"] for r in rows)}


def is_oom(error):
    return "out of memory" in str(error).lower()


def with_oom_retry(tag, batch, function):
    """Llama function(batch); ante CUDA sin memoria reintenta una sola vez con batch=8."""
    import torch

    try:
        return function(batch)
    except Exception as error:
        if not is_oom(error) or batch <= 8:
            raise
    print(f"OOM {tag}: se reintenta una vez con batch=8 (antes {batch})", flush=True)
    gc.collect()
    torch.cuda.empty_cache()
    return function(8)


def run(tag, cfg, folds, digest, truth):
    done = tc.RUNS / tag / "result.json"
    if done.exists():
        return json.loads(done.read_text(encoding="utf-8"))
    path = tc.RUNS / tag / "oof_predictions.json"
    if tag in ("base", "freeze0"):  # ya entrenadas en P4: no se repiten
        oof = json.loads(path.read_text(encoding="utf-8"))
    else:
        oof, _ = with_oom_retry(tag, cfg.get("batch", tc.BATCH), lambda batch: tc.run_cv(
            folds, SimpleNamespace(tag=tag, **{**cfg, "batch": batch}), digest))
    result = {"tag": tag, **cfg, **score(truth, oof), **registered(tag)}
    done.write_text(json.dumps(result), encoding="utf-8")
    return result


def search(folds, digest, truth):
    HPO.mkdir(parents=True, exist_ok=True)
    clock = HPO / "inicio.txt"
    if not clock.exists():
        clock.write_text(str(time.time()))
    start = float(clock.read_text())
    results, failed, skipped = [], [], []
    for tag, cfg in sample_configs():
        if time.time() - start > MAX_SECONDS:
            skipped.append({"tag": tag, **cfg})
            continue
        try:
            result = run(tag, cfg, folds, digest, truth)
            result.update(latency(tag, cfg, folds[0]))
        except Exception as error:  # se registra y se sigue
            # Sin memoria = configuración no evaluada, no un resultado del método.
            failed.append({"tag": tag, **cfg, "sin_memoria": is_oom(error),
                           "error": str(error)[:300]})
            print(f"FALLO {tag}: {error}", flush=True)
            continue
        results.append(result)
        print(f"CONFIG {tag} mAP50 {result['mAP50']:.3f} recall {result['recall']:.3f} "
              f"transcurrido {time.time() - start:.0f} s", flush=True)

    base = next(r for r in results if r["tag"] == "base")
    best = max(results, key=lambda r: r["mAP50"])
    # Confirmación en la partición alternativa (mismos datos: no es independiente).
    groups = alternative_groups()
    by_group = images_by_group()
    alt_folds = [[p for g in fold for p in by_group[g]] for fold in groups]
    confirm = {}
    for role, row in (("base", base), ("mejor", best)):
        if role == "mejor" and best["tag"] == "base":
            continue
        cfg = {k: row[k] for k in (*SPACE, "batch")}
        tag = f"alt/{row['tag'].replace('/', '_')}"
        confirm[role] = run(tag, cfg, alt_folds, digest, truth)
    adopted = best["tag"] != "base" and confirm["mejor"]["mAP50"] > confirm["base"]["mAP50"]
    chosen = best if adopted else base
    summary = {"resultados": results, "fallidas": failed, "sin_correr": skipped,
               "particion_alternativa": groups, "confirmacion": confirm,
               "mejor": best["tag"], "adoptada": adopted, "elegida": chosen,
               "segundos_totales": round(time.time() - start, 1)}
    (HPO / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"MEJOR {best['tag']} ADOPTADA {adopted} ELEGIDA {chosen['tag']}", flush=True)


def curve(folds, digest, truth):
    """mAP@0.5 y recall de Falla contra el número de grupos de entrenamiento."""
    summary = json.loads((HPO / "summary.json").read_text(encoding="utf-8"))
    chosen = summary["elegida"]
    cfg = {k: chosen[k] for k in (*SPACE, "batch")}
    by_group = images_by_group()
    rows = read_manifest()
    fold_groups = [list(f) for f in assign_folds(rows)]
    rng = random.Random(SEED)
    plan = []  # por tamaño: 2 subconjuntos distintos de grupos por pliegue
    for size in (2, 3):
        picks = [rng.sample(list(itertools.combinations(
            sorted(g for g in by_group if g not in held), size)), 2) for held in fold_groups]
        plan += [(size, rep, [p[rep] for p in picks]) for rep in range(2)]
    start, points = time.time(), []
    for size, rep, subsets in plan:
        if time.time() - start > CURVE_SECONDS:
            print("CURVA sin tiempo", flush=True)
            break
        tag = f"curva/n{size}_r{rep}"
        args = SimpleNamespace(tag=tag, **cfg)
        oof = {}
        for i, held in enumerate(folds):
            training = [p for g in subsets[i] for p in by_group[g]]
            assert not set(training) & set(held)
            last = with_oom_retry(tag, args.batch, lambda batch: tc.train(
                f"fold{i}", training, SimpleNamespace(**{**vars(args), "batch": batch}), digest))
            oof.update(tc.predict(last, held, 0.001, cfg["imgsz"]))
        s = score(truth, oof)
        points.append({"grupos": size, "repeticion": rep, "subconjuntos": subsets, **s})
        print(f"CURVA n={size} r={rep} mAP50 {s['mAP50']:.3f} recall {s['recall']:.3f}", flush=True)
        (HPO / "curva.json").write_text(json.dumps({
            "config": cfg, "puntos": points,
            "completo": {"grupos": 4, "mAP50": chosen["mAP50"], "recall": chosen["recall"]}},
            indent=1), encoding="utf-8")
    print("FIN", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=("search", "curve"))
    step = parser.parse_args().step
    folds, digest = tc.setup()
    truth, _ = ev.load_ground_truth()
    (search if step == "search" else curve)(folds, digest, truth)
    if step == "search":
        print("FIN", flush=True)


if __name__ == "__main__":
    main()
