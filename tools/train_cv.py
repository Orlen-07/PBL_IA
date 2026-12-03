"""P4: entrenamiento agrupado k=3, predicciones fuera de pliegue, modelo final y baseline COCO.

Uso (con el venv de entrenamiento):
  .venv-train/Scripts/python tools/train_cv.py [--freeze 10 --lr0 0.001 --tag base] [--cv-only]
  ... [--model yolo11s --imgsz 960 --epochs 40] [--final-only --version v0.2]

Sin early stopping: épocas fijas, val=False y se usa last.pt (docs/decisions/004-modelo.md).
Salidas en runs/<tag>/ (ignorado). El modelo final se copia a models/<version>/best.pt.
"""
import argparse
import csv
import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_splits import ROOT, SPLITS, data_hash, read_manifest  # noqa: E402

RUNS = ROOT / "runs"
YOLO_DIR = ROOT / "data/interim/yolo"
NAMES = ["Cuchilla", "Falla", "Mango"]
EPOCHS, IMGSZ, BATCH, SEED = 100, 640, 16, 0


def prepare_data():
    """Copia imágenes y labels (para no escribir cachés dentro de data/raw)."""
    rows = read_manifest()
    splits = json.loads(SPLITS.read_text(encoding="utf-8"))
    if splits["data_hash"] != data_hash(rows):
        raise SystemExit("splits.json no coincide con el manifiesto: correr make_splits.py")
    for sub in ("images", "labels"):
        (YOLO_DIR / sub).mkdir(parents=True, exist_ok=True)
    for r in rows:
        image = ROOT / r["ruta"]
        shutil.copy2(image, YOLO_DIR / "images" / image.name)
        label = image.parent.parent / "labels" / (image.stem + ".txt")
        shutil.copy2(label, YOLO_DIR / "labels" / label.name)
    folds = [[YOLO_DIR / "images" / Path(p).name for p in f["val"]] for f in splits["folds"]]
    return folds, splits["data_hash"]


def write_yaml(name, images):
    """`val` apunta al propio entrenamiento: el pliegue retenido nunca entra al entrenador."""
    listing = YOLO_DIR / f"{name}.txt"
    listing.write_text("".join(f"{p.as_posix()}\n" for p in images), encoding="utf-8")
    path = YOLO_DIR / f"{name}.yaml"
    path.write_text(f"train: {listing.as_posix()}\nval: {listing.as_posix()}\n"
                    f"names: {json.dumps(NAMES)}\n", encoding="utf-8")
    return path


def register(row):
    path = RUNS / "registry.csv"
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(row))
        if new:
            writer.writeheader()
        writer.writerow(row)


def git_commit():
    run = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return run("rev-parse", "--short", "HEAD") + ("-dirty" if run("status", "--porcelain") else "")


def train(name, images, args, digest):
    import torch
    import ultralytics
    from ultralytics import YOLO

    weights = f"{args.model}.pt"
    model = YOLO(weights)
    hyper = dict(epochs=args.epochs, imgsz=args.imgsz, batch=getattr(args, "batch", BATCH), seed=SEED, deterministic=True,
                 freeze=args.freeze, optimizer="AdamW", lr0=args.lr0, hsv_h=0.0,
                 val=False, patience=0)
    start = time.time()

    def progress(trainer):
        epoch = trainer.epoch + 1
        if epoch == 1 or epoch % 25 == 0:
            print(f"PROGRESO {args.tag}/{name} epoca {epoch}/{args.epochs} "
                  f"segundos {time.time() - start:.0f}", flush=True)

    used = {}
    model.add_callback("on_fit_epoch_end", progress)
    # Ultralytics puede reducir el batch si falta memoria: se registra el real.
    model.add_callback("on_train_end", lambda t: used.update(batch=t.batch_size))
    model.train(data=str(write_yaml(name, images)), project=str(RUNS / args.tag), name=name,
                exist_ok=True, plots=False, device=0, **hyper)
    seconds = time.time() - start
    hyper["batch"] = used.get("batch", hyper["batch"])
    last = RUNS / args.tag / name / "weights/last.pt"
    register({"fecha": datetime.datetime.now().isoformat(timespec="seconds"),
              "corrida": f"{args.tag}/{name}", "commit": git_commit(), "data_hash": digest,
              "semilla": SEED, "pesos_iniciales": weights, "python": platform.python_version(),
              "torch": torch.__version__, "ultralytics": ultralytics.__version__,
              "gpu": torch.cuda.get_device_name(0), "hiperparametros": json.dumps(hyper),
              "n_train": len(images), "segundos": round(seconds, 1)})
    print(f"TIEMPO {args.tag}/{name} {seconds:.0f} s", flush=True)
    return last


def predict(weights, images, conf, imgsz=IMGSZ):
    from ultralytics import YOLO

    model = YOLO(str(weights))
    out = {}
    for path in images:
        result = model.predict(str(path), imgsz=imgsz, conf=conf, device=0, verbose=False)[0]
        out[path.name] = [
            {"label": result.names[int(c)], "score": round(float(s), 6),
             "bbox": [round(float(v), 2) for v in (x1, y1, x2 - x1, y2 - y1)]}
            for (x1, y1, x2, y2), s, c in zip(result.boxes.xyxy.tolist(),
                                              result.boxes.conf.tolist(),
                                              result.boxes.cls.tolist())]
    return out


def run_cv(folds, args, digest):
    """Entrena cada pliegue y guarda predicciones fuera de pliegue y de entrenamiento."""
    out = RUNS / args.tag
    out.mkdir(parents=True, exist_ok=True)
    oof, seconds = {}, 0.0
    for i, held_out in enumerate(folds):
        training = [p for j, fold in enumerate(folds) if j != i for p in fold]
        assert not set(training) & set(held_out)
        start = time.time()
        last = train(f"fold{i}", training, args, digest)
        seconds += time.time() - start
        oof.update(predict(last, held_out, 0.001, args.imgsz))
        (out / "oof_predictions.json").write_text(json.dumps(oof), encoding="utf-8")
        # Solo diagnóstico de sobreajuste: no se usa para elegir nada.
        (out / f"train_predictions_fold{i}.json").write_text(
            json.dumps(predict(last, training, 0.001, args.imgsz)), encoding="utf-8")
    return oof, seconds


def setup():
    """Datos listos, descargas de pesos fuera de git y sin telemetría."""
    folds, digest = prepare_data()
    (RUNS / "weights").mkdir(parents=True, exist_ok=True)
    os.chdir(RUNS / "weights")
    from ultralytics import settings
    settings.update({"sync": False})
    return folds, digest


def save_final(folds, args, digest):
    """Modelo final con los 6 grupos, saneado, en models/<version>/."""
    from sanitize_ckpt import clean_text, sanitize

    last = train("final", [p for fold in folds for p in fold], args, digest)
    version = ROOT / "models" / args.version
    version.mkdir(parents=True, exist_ok=True)
    shutil.copy2(last, version / "best.pt")  # copia de last.pt; no hay "mejor" por validación
    sanitize(version / "best.pt")
    text = (last.parent.parent / "args.yaml").read_text(encoding="utf-8")
    (version / "args.yaml").write_text(clean_text(text), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--freeze", type=int, default=10)
    parser.add_argument("--lr0", type=float, default=0.001)
    parser.add_argument("--tag", default="base")
    parser.add_argument("--model", default="yolo11n")
    parser.add_argument("--imgsz", type=int, default=IMGSZ)
    parser.add_argument("--epochs", type=int, default=EPOCHS)
    parser.add_argument("--batch", type=int, default=BATCH)
    parser.add_argument("--version", default="v0.1")
    parser.add_argument("--final-only", action="store_true")
    parser.add_argument("--cv-only", action="store_true", help="sin modelo final ni baseline")
    args = parser.parse_args()

    folds, digest = setup()
    if not args.final_only:
        run_cv(folds, args, digest)
    if args.cv_only:
        print("FIN")
        return
    save_final(folds, args, digest)
    if not args.final_only:
        everything = [p for fold in folds for p in fold]
        baseline = predict("yolov8n.pt", everything, conf=0.25)  # COCO original, como el servicio
        (RUNS / args.tag / "coco_predictions.json").write_text(json.dumps(baseline), encoding="utf-8")
    print("FIN")


if __name__ == "__main__":
    main()
