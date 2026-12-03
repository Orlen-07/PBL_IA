"""Partición agrupada k=3 según la Adenda A de docs/PLAN_PROYECTO.md (solo biblioteca estándar).

Añade grupo_final, pliegue y sha256_label a data/MANIFEST.csv, escribe data/splits.json y,
si existen los datos crudos, copia las fotos grupales a data/interim/grupales/.
Correr después de tools/audit_dataset.py (que regenera el manifiesto sin estas columnas).

No usa sklearn: GroupKFold equilibra número de muestras, y aquí hay que equilibrar cajas de
Falla. Con 6 grupos se evalúan las 15 formas de armar 3 parejas y se elige la mejor.
"""
import csv
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data/MANIFEST.csv"
SPLITS = ROOT / "data/splits.json"
GROUP_PHOTOS = ROOT / "data/interim/grupales"
MERGES = {"M03": "M03_04", "M04": "M03_04", "M07": "M07_08", "M08": "M07_08"}
EXCLUDED = "MULTI"
K = 3
HASHED = ("ruta", "sha256", "sha256_label", "grupo_final", "n_cajas", "n_cajas_falla")


def read_manifest(path=MANIFEST):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def data_hash(rows):
    """Hash del contenido relevante; no depende de finales de línea ni del orden."""
    text = "\n".join(sorted("|".join(r[k] for k in HASHED) for r in rows))
    return hashlib.sha256(text.encode()).hexdigest()


def pairings(items):
    if not items:
        yield []
        return
    first, rest = items[0], items[1:]
    for i, other in enumerate(rest):
        for tail in pairings(rest[:i] + rest[i + 1:]):
            yield [(first, other)] + tail


def assign_folds(rows):
    """Minimiza el desbalance de cajas de Falla; desempata por número de imágenes."""
    stats = {}
    for r in rows:
        if r["grupo_final"] != EXCLUDED:
            s = stats.setdefault(r["grupo_final"], [0, 0])
            s[0] += int(r["n_cajas_falla"])
            s[1] += 1
    if len(stats) != 2 * K:
        raise SystemExit(f"se esperaban {2 * K} grupos y hay {len(stats)}: {sorted(stats)}")

    def cost(folds):
        spread = []
        for i in (0, 1):
            totals = [sum(stats[g][i] for g in fold) for fold in folds]
            spread.append(max(totals) - min(totals))
        return spread, folds

    return sorted(min(pairings(sorted(stats)), key=cost))


def main():
    rows = read_manifest()
    has_raw = (ROOT / rows[0]["ruta"]).exists()
    for r in rows:
        r["grupo_final"] = MERGES.get(r["grupo"], r["grupo"])
        if has_raw:
            image = ROOT / r["ruta"]
            label = image.parent.parent / "labels" / (image.stem + ".txt")
            r["sha256_label"] = hashlib.sha256(label.read_bytes()).hexdigest() if label.exists() else ""
    if any(r["grupo_final"] == "SIN_GRUPO" for r in rows):
        raise SystemExit("hay imágenes sin grupo: revisar tools/machete_groups.csv")

    folds = assign_folds(rows)
    fold_of = {g: i for i, fold in enumerate(folds) for g in fold}
    for r in rows:
        r["pliegue"] = str(fold_of.get(r["grupo_final"], ""))

    with open(MANIFEST, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    out = {"protocolo": "GroupKFold k=3 sin test congelado (Adenda A)",
           "data_hash": data_hash(rows), "folds": [], "excluidas": []}
    for i, fold in enumerate(folds):
        val = [r for r in rows if r["pliegue"] == str(i)]
        out["folds"].append({"pliegue": i, "grupos": list(fold),
                             "n_imagenes": len(val),
                             "n_cajas_falla": sum(int(r["n_cajas_falla"]) for r in val),
                             "val": sorted(r["ruta"] for r in val)})
    out["excluidas"] = sorted(r["ruta"] for r in rows if r["grupo_final"] == EXCLUDED)
    SPLITS.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")

    if has_raw:
        GROUP_PHOTOS.mkdir(parents=True, exist_ok=True)
        for path in out["excluidas"]:
            image = ROOT / path
            shutil.copy2(image, GROUP_PHOTOS / image.name)
            label = image.parent.parent / "labels" / (image.stem + ".txt")
            if label.exists():
                shutil.copy2(label, GROUP_PHOTOS / label.name)

    print("pliegue  grupos            imagenes  cajas_falla  sin_falla")
    for f in out["folds"]:
        sin = sum(r["pliegue"] == str(f["pliegue"]) and r["n_cajas_falla"] == "0" for r in rows)
        print(f"{f['pliegue']:<8} {' + '.join(f['grupos']):<17} {f['n_imagenes']:>8} "
              f"{f['n_cajas_falla']:>12} {sin:>10}")
    print("excluidas (grupales):", len(out["excluidas"]), "| data_hash:", out["data_hash"][:12])


if __name__ == "__main__":
    main()
