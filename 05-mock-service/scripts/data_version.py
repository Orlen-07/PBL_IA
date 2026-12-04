"""Versión de datos por contenido: ds-<12 hex> sobre las fotos, las etiquetas y classes.txt.

Uso: python scripts/data_version.py carpeta_dataset      (con images/, labels/ y classes.txt, formato YOLO)
El valor va en 03-models/registry.json (data_version) y como argumento DATA_VERSION de export_onnx.py.
Cambia si se modifica un píxel, una caja, una clase o el nombre de un archivo; no depende del orden
ni de los finales de línea (CRLF/LF) de las etiquetas.
"""
import hashlib
import sys
from pathlib import Path

IMAGES = (".jpg", ".jpeg", ".png")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def data_version(root) -> tuple[str, dict]:
    """Devuelve (versión, resumen). Lanza FileNotFoundError si faltan images/ o labels/."""
    root = Path(root)
    photos = sorted(p for p in (root / "images").iterdir() if p.suffix.lower() in IMAGES)
    labels = sorted((root / "labels").glob("*.txt"))
    lines = [f"image|{p.name}|{_sha(p.read_bytes())}" for p in photos]
    lines += [f"label|{p.name}|{_sha(_lf(p.read_bytes()))}" for p in labels]
    classes = root / "classes.txt"
    if classes.is_file():
        lines.append("classes|" + _sha(_lf(classes.read_bytes()).strip()))
    digest = _sha("\n".join(lines).encode())
    stems = {p.stem for p in photos}
    summary = {"images": len(photos), "labels": len(labels),
               "sin_etiqueta": len(stems - {p.stem for p in labels}),
               "etiqueta_sin_foto": len({p.stem for p in labels} - stems)}
    return "ds-" + digest[:12], summary


if __name__ == "__main__":
    version, info = data_version(sys.argv[1])
    print(version)
    print(", ".join(f"{k}={v}" for k, v in info.items()), file=sys.stderr)
