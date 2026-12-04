"""Envoltura del modelo YOLO. Ultralytics se importa al cargar (no al importar el módulo)."""
import json
import threading
from pathlib import Path

DEFECT_CLASS = "Falla"  # "Cuchilla" y "Mango" son partes de la pieza, no defectos
PART_CLASSES = ("Cuchilla", "Mango")
CONF_FLOOR = 0.05
PART_MIN_SCORE = 0.25   # una parte detectada con menos puntaje no cuenta como "la pieza"
MIN_INSIDE = 0.5        # fracción mínima de la caja Falla que debe quedar dentro de una parte


def inside_fraction(box, part):
    """Fracción del área de `box` (x1, y1, x2, y2) que cae dentro de `part`."""
    w = min(box[2], part[2]) - max(box[0], part[0])
    h = min(box[3], part[3]) - max(box[1], part[1])
    area = (box[2] - box[0]) * (box[3] - box[1])
    return max(0.0, w) * max(0.0, h) / area if area > 0 else 0.0


def postprocess(boxes, names, thr, require_part=True):
    """boxes: [(x1, y1, x2, y2, score, class_id)] -> (veredicto, confianza, detecciones, score_max).

    La pieza es DEFECTO si hay al menos una caja de la clase "Falla" con score >= thr.
    Con `require_part`, una caja Falla debe quedar (en su mayor parte) sobre una caja Cuchilla o Mango:
    así se descartan las falsas alarmas del fondo (agujeros del estante). Si el modelo no detecta
    ninguna parte, no hay con qué comparar y se conservan todas las cajas Falla.
    """
    parts = [b[:4] for b in boxes if names[b[5]] in PART_CLASSES and b[4] >= PART_MIN_SCORE]
    dets, top = [], 0.0
    for x1, y1, x2, y2, score, cls in boxes:
        if names[cls] != DEFECT_CLASS:
            continue
        if require_part and parts and max(inside_fraction((x1, y1, x2, y2), p) for p in parts) < MIN_INSIDE:
            continue
        top = max(top, score)
        if score >= thr:
            dets.append({"bbox": [round(x1), round(y1), round(x2 - x1), round(y2 - y1)],
                         "score": round(score, 4), "label": names[cls]})
    dets.sort(key=lambda d: d["score"], reverse=True)
    if dets:
        return "DEFECTO", dets[0]["score"], dets, top
    return "OK", 1 - top, [], top


class Detector:
    def __init__(self, path: str, imgsz: int = 960, thr: float = 0.25):
        from ultralytics import YOLO

        self.model = YOLO(path)
        if DEFECT_CLASS not in self.model.names.values():
            raise ValueError(f"El modelo {path} no tiene la clase '{DEFECT_CLASS}': {self.model.names}")
        self.imgsz, self.thr = imgsz, thr
        self._lock = threading.Lock()

    def predict(self, img):
        with self._lock:
            r = self.model.predict(img, imgsz=self.imgsz, conf=CONF_FLOOR, verbose=False)[0]
        boxes = [(*b.xyxy[0].tolist(), float(b.conf), int(b.cls)) for b in r.boxes]
        return postprocess(boxes, r.names, self.thr)


def letterbox(img, size: int, stride: int = 32):
    """Escala el lado mayor a `size` y rellena hasta múltiplos de `stride` (igual que Ultralytics con .pt)."""
    import numpy as np
    from PIL import Image

    w, h = img.size
    r = min(size / w, size / h)
    nw, nh = round(w * r), round(h * r)
    dw, dh = (-nw) % stride / 2, (-nh) % stride / 2
    left, top = round(dw - 0.1), round(dh - 0.1)
    canvas = Image.new("RGB", (nw + round(dw * 2), nh + round(dh * 2)), (114, 114, 114))
    try:  # mismo redimensionado que Ultralytics; sin OpenCV (pruebas de CI) se usa Pillow
        import cv2

        resized = Image.fromarray(cv2.resize(np.asarray(img), (nw, nh), interpolation=cv2.INTER_LINEAR))
    except ImportError:
        resized = img.resize((nw, nh), Image.BILINEAR)
    canvas.paste(resized, (left, top))
    x = np.asarray(canvas, dtype=np.float32).transpose(2, 0, 1)[None] / 255.0
    return np.ascontiguousarray(x), r, left, top


def decode(output, r, left, top, size, iou_thr: float, floor: float = CONF_FLOOR):
    """Adaptador "ultralytics-detect" (YOLOv8/YOLO11): salida (1, 4 + clases, N) -> cajas tras NMS por clase."""
    import numpy as np

    pred = output[0].T
    classes = pred[:, 4:].argmax(1)
    scores = pred[:, 4:].max(1)
    mask = scores >= floor
    pred, classes, scores = pred[mask], classes[mask], scores[mask]
    cx, cy, bw, bh = pred[:, 0], pred[:, 1], pred[:, 2], pred[:, 3]
    xyxy = np.stack([(cx - bw / 2 - left) / r, (cy - bh / 2 - top) / r,
                     (cx + bw / 2 - left) / r, (cy + bh / 2 - top) / r], 1)
    xyxy[:, [0, 2]] = xyxy[:, [0, 2]].clip(0, size[0])
    xyxy[:, [1, 3]] = xyxy[:, [1, 3]].clip(0, size[1])
    areas = (xyxy[:, 2] - xyxy[:, 0]) * (xyxy[:, 3] - xyxy[:, 1])
    keep, order = [], scores.argsort()[::-1]
    while order.size and len(keep) < 300:
        i, rest = order[0], order[1:]
        keep.append(i)
        inter = (np.minimum(xyxy[i, 2:], xyxy[rest, 2:]) - np.maximum(xyxy[i, :2], xyxy[rest, :2])).clip(0).prod(1)
        iou = inter / (areas[i] + areas[rest] - inter + 1e-9)
        order = rest[(iou <= iou_thr) | (classes[rest] != classes[i])]
    return [(*xyxy[i].tolist(), float(scores[i]), int(classes[i])) for i in keep]


class OnnxDetector:
    """Modelo .onnx más su .json (clases, resolución, umbrales y datos de versión). No necesita Ultralytics."""

    def __init__(self, path: str):
        import onnxruntime as ort

        cfg = json.loads(Path(path).with_suffix(".json").read_text(encoding="utf-8"))
        if cfg["adapter"] != "ultralytics-detect":
            raise ValueError(f"Adaptador no soportado: {cfg['adapter']}")
        if DEFECT_CLASS not in cfg["classes"]:
            raise ValueError(f"El modelo {path} no tiene la clase '{DEFECT_CLASS}'")
        self.names, self.imgsz = cfg["classes"], cfg["imgsz"]
        self.thr, self.iou = cfg["threshold"], cfg["iou"]
        self.meta = {k: cfg[k] for k in ("model", "version", "model_sha256", "data_version", "threshold")}
        self.session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self._lock = threading.Lock()

    def predict(self, img):
        x, r, left, top = letterbox(img, self.imgsz)
        with self._lock:
            out = self.session.run(None, {self.session.get_inputs()[0].name: x})[0]
        return postprocess(decode(out, r, left, top, img.size, self.iou), self.names, self.thr)


def load_detector(path: str, imgsz: int, thr: float):
    return OnnxDetector(path) if str(path).endswith(".onnx") else Detector(path, imgsz, thr)
