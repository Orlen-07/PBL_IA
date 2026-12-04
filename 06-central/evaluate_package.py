"""Mide un paquete ONNX sobre el conjunto fijo (export YOLO de Label Studio) y escribe metrics.json.

Uso (desde la raíz): python 06-central/evaluate_package.py carpeta_paquete carpeta_golden
La carpeta golden tiene images/, labels/ y classes.txt.
"""
import hashlib
import json
import resource
import sys
import time
from pathlib import Path

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "05-mock-service"))
from app.detector import OnnxDetector


def iou(a, b):
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = w * h
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0


package, golden = Path(sys.argv[1]), Path(sys.argv[2])
falla = (golden / "classes.txt").read_text(encoding="utf-8").split().index("Falla")
photos = sorted(p for p in (golden / "images").iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
if not photos:
    sys.exit("No hay fotos en images/")
det = OnnxDetector(str(package / "model.onnx"))
digest, times = hashlib.sha256(), []
tp = fn = fp = tn = hits = total = 0
det.predict(Image.new("RGB", (960, 960)))  # calentamiento
for p in photos:
    label = golden / "labels" / (p.stem + ".txt")
    text = label.read_text(encoding="utf-8") if label.is_file() else ""
    digest.update(p.read_bytes() + text.encode())
    img = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    W, H = img.size
    truth = []
    for line in text.splitlines():
        parts = line.split()
        if parts and int(parts[0]) == falla:
            x, y, w, h = map(float, parts[1:5])
            truth.append(((x - w / 2) * W, (y - h / 2) * H, (x + w / 2) * W, (y + h / 2) * H))
    t0 = time.perf_counter()
    verdict, _, dets, _ = det.predict(img)
    times.append((time.perf_counter() - t0) * 1000)
    defect = verdict == "DEFECTO"
    tp += bool(truth) and defect
    fn += bool(truth) and not defect
    fp += not truth and defect
    tn += not truth and not defect
    free = [(d["bbox"][0], d["bbox"][1], d["bbox"][0] + d["bbox"][2], d["bbox"][1] + d["bbox"][3]) for d in dets]
    for t in truth:
        total += 1
        best = max(free, key=lambda b: iou(t, b), default=None)
        if best and iou(t, best) >= 0.5:
            hits += 1
            free.remove(best)
if not total:
    sys.exit("El conjunto no tiene cajas Falla")
result = {"test_set": "golden-" + digest.hexdigest()[:12], "images": len(photos),
          "model_sha256": hashlib.sha256((package / "model.onnx").read_bytes()).hexdigest(),
          "recall": tp / (tp + fn), "fpr": fp / (fp + tn) if fp + tn else None, "box_recall": hits / total,
          "p95_ms": sorted(times)[int(0.95 * (len(times) - 1))],
          "peak_mem_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}
(package / "metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
