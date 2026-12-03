"""Quita rutas locales (y con ellas el usuario del sistema) de un checkpoint de Ultralytics.

Uso: .venv-train/Scripts/python tools/sanitize_ckpt.py models/v0.1/best.pt
No toca los pesos: lo comprueba antes de terminar.
"""
import os
import re
import sys
import zipfile
from pathlib import Path, PurePath

ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()


def clean_text(text):
    for prefix, repl in ((ROOT, ""), (HOME, "~/")):
        pattern = r"[\\/]+".join(map(re.escape, re.split(r"[\\/]+", str(prefix))))
        text = re.sub(pattern + r"[\\/]*", repl, text, flags=re.IGNORECASE)
    return text


def clean(obj, seen):
    """Recorre dicts, listas y objetos (incluidos los módulos) limpiando cadenas."""
    if isinstance(obj, str):
        return clean_text(obj)
    if isinstance(obj, PurePath):
        return clean_text(str(obj)).replace("\\", "/")
    if id(obj) in seen:
        return obj
    seen.add(id(obj))
    if isinstance(obj, dict):
        for key in list(obj):
            obj[key] = clean(obj[key], seen)
    elif isinstance(obj, list):
        obj[:] = [clean(v, seen) for v in obj]
    elif isinstance(obj, tuple) and type(obj) is tuple:
        return tuple(clean(v, seen) for v in obj)
    elif hasattr(obj, "__dict__") and not isinstance(obj, type) and not callable(getattr(obj, "numpy", None)):
        for key, value in list(vars(obj).items()):
            vars(obj)[key] = clean(value, seen)
    return obj


def leaks(path):
    user = HOME.name.lower().encode()
    with zipfile.ZipFile(path) as z:
        return [n for n in z.namelist() if n.endswith(".pkl") and user in z.read(n).lower()]


def sanitize(path):
    import torch

    path = Path(path)
    load = lambda p: torch.load(p, map_location="cpu", weights_only=False)
    weights = lambda c: (c.get("ema") or c["model"]).state_dict()
    ckpt = load(path)
    before = {k: v.clone() for k, v in weights(ckpt).items()}
    ckpt = clean(ckpt, set())
    temp = path.with_suffix(".tmp")
    torch.save(ckpt, temp)
    after = weights(load(temp))
    assert before.keys() == after.keys() and all(torch.equal(before[k], after[k]) for k in before)
    os.replace(temp, path)
    if leaks(path):
        raise SystemExit(f"quedan rutas con el usuario en {path}")
    print(f"saneado: {path.as_posix()} (pesos idénticos)")


if __name__ == "__main__":
    for argument in sys.argv[1:]:
        sanitize(argument)
