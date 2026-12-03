"""Detector con la interfaz de la sección 7 del plan. Ultralytics se importa al cargar."""
import json
import logging
import math
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

log = logging.getLogger("pc10")


@dataclass
class Result:
    verdict: str
    confidence: float
    detections: list = field(default_factory=list)  # [(bbox_xywh, score crudo, label)]
    inference_ms: float = 0.0
    max_score: float = 0.0  # score crudo máximo de las clases de defecto


def decide(raw, defect_classes, tau, calibration=None):
    """Regla D5 sobre [(bbox, score, label)]: (veredicto, confianza, detecciones, score máximo).

    Con calibración (Platt), confidence = p si DEFECTO y 1 - p si OK; sin ella, la de D5.
    """
    wanted = {c.casefold() for c in defect_classes}
    defects = [d for d in raw if d[2].casefold() in wanted]
    top = max((d[1] for d in defects), default=0.0)
    found = sorted((d for d in defects if d[1] >= tau), key=lambda d: -d[1])
    verdict = "DEFECTO" if found else "OK"
    if calibration is None:
        p = top
    else:
        p = 1 / (1 + math.exp(-(calibration["a"] * top + calibration["b"])))
    return verdict, p if found else 1 - p, found, top


class Detector:
    def __init__(self, path, defect_classes=("Falla",), tau=0.0132, imgsz=640):
        self.path = Path(path)
        self.defect_classes, self.tau, self.imgsz = tuple(defect_classes), tau, imgsz
        self.model, self.calibration = None, None
        self._lock = threading.Lock()

    def load(self):
        """Carga única al arrancar y calentamiento. calibration.json va junto a los pesos."""
        from ultralytics import YOLO

        if not self.path.is_file():
            raise FileNotFoundError(f"no existen los pesos: {self.path}")
        model = YOLO(str(self.path))
        names = {n.casefold() for n in model.names.values()}
        missing = [c for c in self.defect_classes if c.casefold() not in names]
        if missing or not self.defect_classes:
            # Sin esta comprobación, un modelo equivocado respondería OK a todo.
            raise ValueError(f"el modelo no tiene las clases de defecto {missing}")
        calibration = self.path.parent / "calibration.json"
        if calibration.is_file():
            self.calibration = json.loads(calibration.read_text(encoding="utf-8"))
        else:
            log.warning("sin %s: confidence queda sin calibrar (D5)", calibration)
        self.model = model
        self._infer(Image.new("RGB", (self.imgsz, self.imgsz)))

    def _infer(self, image):
        return self.model.predict(image, imgsz=self.imgsz, conf=min(0.001, self.tau),
                                  verbose=False)[0]

    def predict(self, pil_image) -> Result:
        with self._lock:
            start = time.perf_counter()
            r = self._infer(pil_image)
            elapsed = (time.perf_counter() - start) * 1000
        raw = []
        for (x1, y1, x2, y2), score, cls in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(),
                                                r.boxes.cls.tolist()):
            bbox = [round(x1), round(y1), round(x2 - x1), round(y2 - y1)]
            raw.append((bbox, score, r.names[int(cls)]))
        verdict, confidence, found, top = decide(raw, self.defect_classes, self.tau,
                                                 self.calibration)
        return Result(verdict, confidence, found, elapsed, top)
