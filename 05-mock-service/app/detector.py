"""Envoltura del modelo YOLO. Ultralytics se importa al cargar (no al importar el módulo)."""
import threading


class Detector:
    def __init__(self, path: str, imgsz: int = 640, thr: float = 0.25):
        from ultralytics import YOLO

        self.model = YOLO(path)
        self.imgsz, self.thr = imgsz, thr
        self._lock = threading.Lock()

    def predict(self, img):
        """Devuelve (veredicto, confianza, detecciones). Pieza con alguna caja >= umbral = DEFECTO."""
        with self._lock:
            r = self.model.predict(img, imgsz=self.imgsz, conf=0.05, verbose=False)[0]
        dets, low = [], 0.0
        for b in r.boxes:
            s = float(b.conf)
            if s < self.thr:
                low = max(low, s)
                continue
            x1, y1, x2, y2 = b.xyxy[0].tolist()
            dets.append({"bbox": [round(x1), round(y1), round(x2 - x1), round(y2 - y1)],
                         "score": round(s, 4), "label": r.names[int(b.cls)]})
        if dets:
            return "DEFECTO", max(d["score"] for d in dets), dets
        return "OK", 1 - low, []
