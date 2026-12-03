"""Ejemplos para el reporte: envía imágenes a /predict y guarda el JSON y la imagen con cajas.

Uso: python scripts/demo_examples.py http://localhost:8000 usuario:clave ../examples/*.jpg
Requiere Pillow. Salida en ../report/figures/.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from smoke_test import call  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "report" / "figures"

if __name__ == "__main__":
    base, cred, *images = sys.argv[1:]
    OUT.mkdir(parents=True, exist_ok=True)
    for path in map(Path, images):
        status, body = call(base.rstrip("/") + "/predict", cred, path)
        if status != 200:
            print(path.name, status, body)
            continue
        d = json.loads(body)
        (OUT / f"{path.stem}.json").write_text(json.dumps(d, indent=2), encoding="utf-8")
        img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        draw = ImageDraw.Draw(img)
        for det in d.get("detections", []):
            x, y, w, h = det["bbox"]
            draw.rectangle([x, y, x + w, y + h], outline="red", width=max(3, img.width // 300))
        img.save(OUT / f"{path.stem}_cajas.jpg")
        print(path.name, d["verdict"], d["confidence"])
