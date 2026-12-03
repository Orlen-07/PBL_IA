"""Compuerta champion/challenger y rollback sobre 03-models/registry.json.

Comparar:  python scripts/gate.py check champion.json challenger.json
Promover:  python scripts/gate.py promote champion.json challenger.json ../03-models/registry.json entrada.json
Revertir:  python scripts/gate.py rollback ../03-models/registry.json
Cada JSON de métricas: {"test_set": "<id>", "recall": 0.0, "fpr": 0.0, "map50_falla": 0.0}
"""
import json
import sys
from pathlib import Path

MIN_RECALL, MAX_FPR = 0.90, 0.20


def evaluate(champion: dict, challenger: dict) -> list[str]:
    """Devuelve los motivos de rechazo (lista vacía = se acepta)."""
    why = []
    if champion["test_set"] != challenger["test_set"]:
        why.append("conjuntos de prueba distintos")
    if challenger["recall"] < max(MIN_RECALL, champion["recall"]):
        why.append("recall insuficiente")
    if challenger["fpr"] > max(MAX_FPR, champion["fpr"]):
        why.append("demasiadas falsas alarmas")
    if challenger["map50_falla"] < champion["map50_falla"] - 0.02:
        why.append("empeora la localización")
    return why


def _load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _save(p, data):
    Path(p).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main(argv):
    cmd, *args = argv
    if cmd == "rollback":
        reg = _load(args[0])
        if not reg.get("previous"):
            sys.exit("No hay versión anterior")
        reg["production"], reg["previous"] = reg["previous"], reg["production"]
        _save(args[0], reg)
        print(f"Producción: {reg['production']}. Restaurar el best.pt de esa versión y reiniciar.")
        return
    why = evaluate(_load(args[0]), _load(args[1]))
    if why:
        sys.exit("RECHAZADO: " + "; ".join(why))
    print("ACEPTADO")
    if cmd == "promote":
        reg, entry = _load(args[2]), _load(args[3])
        reg["models"].append(entry)
        reg["previous"], reg["production"] = reg["production"], entry["model_version"]
        _save(args[2], reg)


if __name__ == "__main__":
    main(sys.argv[1:])
