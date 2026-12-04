"""Compara .pt y ONNX sobre las mismas fotos: veredicto, número de cajas y puntaje máximo.

Uso (desde la raíz): python 05-mock-service/scripts/check_parity.py peso.pt model.onnx carpeta_fotos
"""
import sys
from pathlib import Path

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.detector import Detector, OnnxDetector  # noqa: E402

pt, onnx = Detector(sys.argv[1]), OnnxDetector(sys.argv[2])
photos = sorted(p for p in Path(sys.argv[3]).rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
if not photos:
    sys.exit("No hay fotos")
bad = 0
for p in photos:
    img = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    a, b = pt.predict(img), onnx.predict(img)
    same = a[0] == b[0] and abs(a[3] - b[3]) <= 0.05
    bad += not same
    print(f"{'ok ' if same else 'DIF'} {p.name}: pt={a[0]} {len(a[2])} {a[3]:.3f} | onnx={b[0]} {len(b[2])} {b[3]:.3f}")
print(f"{len(photos) - bad}/{len(photos)} coinciden")
sys.exit(1 if bad else 0)
