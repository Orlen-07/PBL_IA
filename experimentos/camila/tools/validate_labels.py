"""Valida las etiquetas YOLO y genera docs/etiquetas_validacion.md (solo biblioteca estándar).

Uso: python tools/validate_labels.py   (después de tools/make_splits.py)
Sale con código 1 si hay algún error.
"""
import collections
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data/raw/dataset_montaje"
OUT = ROOT / "docs/etiquetas_validacion.md"
EPS = 1e-6


def check_line(parts, n_classes):
    """Devuelve el motivo del error, o None si la línea es válida."""
    if len(parts) != 5:
        return "no tiene 5 campos"
    if not parts[0].isdigit() or int(parts[0]) >= n_classes:
        return "id de clase inválido"
    try:
        x, y, w, h = map(float, parts[1:])
    except ValueError:
        return "coordenada no numérica"
    if not all(0 <= v <= 1 for v in (x, y, w, h)):
        return "coordenada fuera de 0-1"
    if w <= 0 or h <= 0:
        return "ancho o alto nulo"
    return None


def main():
    classes = (DATA / "classes.txt").read_text(encoding="utf-8").split()
    images = {p.stem: p.name for p in (DATA / "images").iterdir() if p.is_file()}
    labels = {p.stem: p for p in (DATA / "labels").glob("*.txt")}
    with open(ROOT / "data/MANIFEST.csv", encoding="utf-8") as f:
        manifest = {Path(r["ruta"]).stem: r for r in csv.DictReader(f)}

    errors, empty, outside = [], [], 0
    boxes = collections.defaultdict(collections.Counter)  # grupo_final -> clase -> cajas
    views = collections.Counter()
    no_falla = collections.Counter()
    for stem in sorted(images):
        group = manifest[stem]["grupo_final"]
        views[group] += 1
        lines = labels[stem].read_text(encoding="utf-8").splitlines() if stem in labels else []
        seen, found = set(), collections.Counter()
        for n, line in enumerate(lines, 1):
            parts = line.split()
            if not parts:
                continue
            reason = check_line(parts, len(classes))
            if reason is None and tuple(parts) in seen:
                reason = "caja duplicada"
            if reason:
                errors.append(f"{stem}.txt línea {n}: {reason}")
                continue
            seen.add(tuple(parts))
            x, y, w, h = map(float, parts[1:])
            outside += (x - w / 2 < -EPS or y - h / 2 < -EPS
                        or x + w / 2 > 1 + EPS or y + h / 2 > 1 + EPS)
            found[classes[int(parts[0])]] += 1
        if stem in labels and not found:
            empty.append(images[stem])
        boxes[group].update(found)
        no_falla[group] += not found["Falla"]

    orphans = sorted(set(labels) - set(images))
    unlabeled = sorted(set(images) - set(labels))
    total = sum(boxes.values(), collections.Counter())
    single = [g for g in sorted(views) if g != "MULTI"]
    nf_single = sum(no_falla[g] for g in single)

    report = [
        "# Validación de etiquetas YOLO (P2 reducida)",
        "Generado por `python tools/validate_labels.py`.",
        "",
        f"- Clases (`classes.txt`): {', '.join(f'{i}={c}' for i, c in enumerate(classes))}.",
        f"- Imágenes: {len(images)} · labels: {len(labels)}.",
        f"- Líneas con error (campos, id de clase, rango 0-1, tamaño nulo, duplicada): {len(errors)}.",
        f"- Labels huérfanos: {len(orphans)} · imágenes sin label: {len(unlabeled)} · "
        f"labels sin ninguna caja: {len(empty)}.",
        f"- Cajas cuyos bordes salen de la imagen (centro y tamaño sí están en 0-1): {outside}.",
        f"- Imágenes sin ninguna caja de Falla: {sum(no_falla.values())} de {len(images)} "
        f"(no grupales: {nf_single} de {sum(views[g] for g in single)}; "
        f"grupales: {no_falla['MULTI']} de {views['MULTI']}).",
        "",
        "## Cajas por grupo final y clase",
        "| Grupo | Imágenes | Sin Falla | " + " | ".join(classes) + " |",
        "|---" * (3 + len(classes)) + "|",
    ]
    for g in sorted(views):
        report.append(f"| {g} | {views[g]} | {no_falla[g]} | "
                      + " | ".join(str(boxes[g][c]) for c in classes) + " |")
    report.append(f"| Total | {len(images)} | {sum(no_falla.values())} | "
                  + " | ".join(str(total[c]) for c in classes) + " |")
    report += ["", "`MULTI` = fotos grupales, fuera de train/val/test.",
               "La validación es de formato: no comprueba que las cajas estén bien puestas."]
    if errors or orphans or unlabeled:
        report += ["", "## Problemas"] + [f"- {e}" for e in errors]
        report += [f"- huérfano: {s}.txt" for s in orphans]
        report += [f"- sin label: {images[s]}" for s in unlabeled]
    OUT.write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(report))
    return 1 if errors or orphans or unlabeled else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
