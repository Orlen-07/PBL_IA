"""Contadores de inferencia por versión, pendientes de enviar al servidor central."""
import threading

_lock = threading.Lock()
_data: dict = {}
KEYS = ("n", "defects", "sum_defect_score", "sum_ms")


def _add(version: str, values: dict) -> None:
    with _lock:
        row = _data.setdefault(version, dict.fromkeys(KEYS, 0))
        for k in KEYS:
            row[k] += values[k]


def record(version: str, verdict: str, top: float, ms: float) -> None:
    defect = verdict == "DEFECTO"
    _add(version, {"n": 1, "defects": int(defect), "sum_defect_score": top if defect else 0, "sum_ms": ms})


def drain() -> dict:
    with _lock:
        out = dict(_data)
        _data.clear()
    return out


def restore(pending: dict) -> None:
    for version, values in pending.items():
        _add(version, values)
