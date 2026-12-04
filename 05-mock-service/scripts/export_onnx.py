"""Exporta un .pt a un paquete ONNX: <salida>/<version>/model.onnx + model.json.

Uso: python export_onnx.py peso.pt VERSION NOMBRE DATA_VERSION carpeta_salida
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

from ultralytics import YOLO

weights, version, name, data_version, out = sys.argv[1:]
dest = Path(out) / version
dest.mkdir(parents=True, exist_ok=True)
model = YOLO(weights)
exported = model.export(format="onnx", imgsz=960, dynamic=True)
shutil.move(exported, dest / "model.onnx")
config = {"adapter": "ultralytics-detect", "classes": [model.names[i] for i in sorted(model.names)],
          "imgsz": 960, "threshold": 0.25, "iou": 0.7, "model": name, "version": version,
          "data_version": data_version,
          "model_sha256": hashlib.sha256((dest / "model.onnx").read_bytes()).hexdigest()}
(dest / "model.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
print("Listo:", dest)
