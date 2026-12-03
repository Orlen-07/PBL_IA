"""Envoltura del modelo YOLO. Ultralytics se importa al cargar (no al importar el módulo)."""
import threading

DEFECT_CLASS = "Falla"  # "Cuchilla" y "Mango" son partes de la pieza, no defectos
CONF_FLOOR = 0.05


def postprocess(boxes, names, thr):
    """boxes: [(x1, y1, x2, y2, score, class_id)] -> (veredicto, confianza, detecciones, score_max).

    La pieza es DEFECTO si hay al menos una caja de la clase "Falla" con score >= thr.
    """
    dets, top = [], 0.0
    for x1, y1, x2, y2, score, cls in boxes:
        if names[cls] != DEFECT_CLASS:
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
