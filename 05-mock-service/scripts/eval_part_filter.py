"""Mide el filtro de partes (Falla fuera de Cuchilla/Mango) sobre un dataset YOLO: sin filtro y con filtro.

Uso (desde 05-mock-service): python scripts/eval_part_filter.py ../03-models/best.pt ruta/dataset_montaje [umbral]
El dataset tiene images/, labels/ y classes.txt. Imprime la matriz de confusión de cada modo y las fotos que
cambian de veredicto: un FN nuevo es un defecto real que el filtro descartó (revisar esa foto a mano).
Ojo: si el peso se entrenó con estas fotos, las cifras son optimistas; sirve para comparar los dos modos.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.detector import CONF_FLOOR, DEFECT_CLASS, postprocess  # noqa: E402


def confusion(rows, key):
    tp = sum(r["truth"] and r[key] for r in rows)
    fn = sum(r["truth"] and not r[key] for r in rows)
    fp = sum(not r["truth"] and r[key] for r in rows)
    tn = sum(not r["truth"] and not r[key] for r in rows)
    return tp, fp, fn, tn


def show(name, rows, key):
    tp, fp, fn, tn = confusion(rows, key)
    recall = tp / (tp + fn) if tp + fn else float("nan")
    fpr = fp / (fp + tn) if fp + tn else float("nan")
    print(f"{name:<12} TP={tp} FP={fp} FN={fn} TN={tn}  recall={recall:.2f}  falsas alarmas={fpr:.2f}")


def main(weights, dataset, thr=0.25):
    from PIL import Image, ImageOps
    from ultralytics import YOLO

    root = Path(dataset)
    falla = (root / "classes.txt").read_text(encoding="utf-8").split().index(DEFECT_CLASS)
    model = YOLO(weights)
    photos = sorted(p for p in (root / "images").iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    rows = []
    for p in photos:
        label = root / "labels" / (p.stem + ".txt")
        lines = label.read_text(encoding="utf-8").splitlines() if label.is_file() else []
        truth = any(x.split() and int(x.split()[0]) == falla for x in lines)
        img = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        r = model.predict(img, imgsz=960, conf=CONF_FLOOR, verbose=False)[0]
        boxes = [(*b.xyxy[0].tolist(), float(b.conf), int(b.cls)) for b in r.boxes]
        rows.append({"name": p.name, "truth": truth,
                     "sin": postprocess(boxes, r.names, thr, require_part=False)[0] == "DEFECTO",
                     "con": postprocess(boxes, r.names, thr)[0] == "DEFECTO"})
    print(f"{len(rows)} fotos, umbral {thr}")
    show("sin filtro", rows, "sin")
    show("con filtro", rows, "con")
    for r in rows:
        if r["sin"] != r["con"]:
            kind = "defecto real descartado (FN nuevo)" if r["truth"] else "falsa alarma eliminada"
            print(f"  {r['name']}: {kind}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.25)
