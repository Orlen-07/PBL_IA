"""Audita el dataset PC10 y genera data/MANIFEST.csv. Solo imprime estadísticas.

Uso: python tools/audit_dataset.py [data/raw/dataset_montaje]
Los grupos (machete físico) se leen de tools/machete_groups.csv (asignación manual,
porque los nombres no traen ID).
"""
import collections
import csv
import hashlib
import itertools
import sys
from pathlib import Path

import imagehash
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()
ROOT = Path(__file__).resolve().parent.parent
DATA = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data/raw/dataset_montaje").resolve()
EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".heic", ".heif"}
NEAR_DUP = 8  # distancia de Hamming máxima del pHash (64 bits)

files = sorted(p for p in DATA.rglob("*") if p.is_file())
images = [p for p in files if p.suffix.lower() in EXTS and "converted" not in p.parts]
classes_file = DATA / "classes.txt"
classes = classes_file.read_text(encoding="utf-8").split() if classes_file.exists() else []
falla_ids = {str(i) for i, c in enumerate(classes) if c.lower() == "falla"}
with open(ROOT / "tools/machete_groups.csv", encoding="utf-8") as f:
    groups = {r["archivo"]: r["grupo"] for r in csv.DictReader(f)}

rows, hashes, corrupt, bad_lines = [], {}, [], 0
fmt, res, exif, boxes = (collections.Counter() for _ in range(4))
for p in images:
    try:
        with Image.open(p) as im:
            im.load()
            fmt[im.format] += 1
            exif[im.getexif().get(274, "sin etiqueta")] += 1
            upright = ImageOps.exif_transpose(im).convert("RGB")
    except Exception:
        corrupt.append(p.name)
        continue
    if p.suffix.lower() in {".heic", ".heif"}:
        out = DATA / "converted" / (p.stem + ".jpg")
        out.parent.mkdir(exist_ok=True)
        upright.save(out, quality=95)
    w, h = upright.size
    res[f"{w}x{h}"] += 1
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    hashes[p.name] = (sha, imagehash.phash(upright))

    label = DATA / "labels" / (p.stem + ".txt")
    ids = []
    if label.exists():
        for line in label.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if not parts:
                continue
            ok = len(parts) == 5 and parts[0].isdigit() and int(parts[0]) < len(classes)
            if ok and all(0 <= float(v) <= 1 for v in parts[1:]):
                ids.append(parts[0])
            else:
                bad_lines += 1
    boxes.update(classes[int(i)] for i in ids)
    n_falla = sum(i in falla_ids for i in ids)
    tag = "sin_anotacion" if not label.exists() else "DEFECTO" if n_falla else "sin_falla"
    rows.append({"ruta": p.relative_to(ROOT).as_posix(), "sha256": sha, "ancho": w, "alto": h,
                 "grupo": groups.get(p.name, "SIN_GRUPO"), "etiqueta": tag,
                 "n_cajas": len(ids), "n_cajas_falla": n_falla})

rows.sort(key=lambda r: r["ruta"])
with open(ROOT / "data/MANIFEST.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)

exact = len(hashes) - len({s for s, _ in hashes.values()})
near = [(a, b) for a, b in itertools.combinations(hashes, 2)
        if hashes[a][1] - hashes[b][1] <= NEAR_DUP]
cross = sum(groups.get(a) != groups.get(b) for a, b in near)
print("imagenes:", len(images), "| formatos:", dict(fmt), "| corruptas:", len(corrupt))
print("resoluciones:", dict(res), "| orientacion EXIF:", dict(exif))
print(f"duplicados exactos: {exact} | casi duplicados (pHash<={NEAR_DUP}): {len(near)} "
      f"(entre grupos distintos: {cross})")
print("carpetas:", dict(collections.Counter(p.parent.relative_to(DATA).as_posix() for p in files)))
print("anotaciones: yolo_txt", sum(p.parent.name == "labels" for p in files),
      "| voc_xml", sum(p.suffix == ".xml" for p in files),
      "| json", [p.name for p in files if p.suffix == ".json"], "| clases:", classes)
print("cajas por clase:", dict(boxes), "| lineas invalidas:", bad_lines)
print("etiquetas por foto:", dict(collections.Counter(r["etiqueta"] for r in rows)))
print("grupo  fotos  fotos_defecto  cajas_falla")
for g in sorted({r["grupo"] for r in rows}):
    sub = [r for r in rows if r["grupo"] == g]
    print(f"{g:6} {len(sub):5} {sum(r['etiqueta'] == 'DEFECTO' for r in sub):10} "
          f"{sum(r['n_cajas_falla'] for r in sub):12}")
single = [r for r in rows if r["grupo"] not in ("MULTI", "SIN_GRUPO")]
machetes = {r["grupo"] for r in single}
defective = {r["grupo"] for r in single if r["n_cajas_falla"]}
print(f"G1: N_img={len(rows)} N_machetes={len(machetes)} n_def={len(defective)} "
      f"n_ok={len(machetes - defective)} cajas_falla={sum(r['n_cajas_falla'] for r in rows)} "
      f"(sin grupales: {sum(r['n_cajas_falla'] for r in single)})")
