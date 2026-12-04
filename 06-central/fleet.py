"""Reglas de la flota: grupos canary/production y qué versión corresponde a cada máquina."""
import math

CANARY_FRACTION = 0.10


def new_state() -> dict:
    return {"production": None, "canary": None, "previous": None, "machines": {}}


def register(state: dict, machine: str) -> str:
    """El grupo se asigna al registrarse y no cambia; los canary son ceil(10 %) de las máquinas."""
    machines = state["machines"]
    if machine not in machines:
        canaries = sum(m["tier"] == "canary" for m in machines.values())
        needed = math.ceil((len(machines) + 1) * CANARY_FRACTION - 1e-9)
        machines[machine] = {"tier": "canary" if canaries < needed else "production"}
    return machines[machine]["tier"]


def desired(state: dict, tier: str) -> str | None:
    return state["canary"] if tier == "canary" and state["canary"] else state["production"]


def release(state: dict, action: str, version: str | None = None) -> None:
    if action == "production":  # carga inicial
        state.update(production=version, canary=None)
    elif action == "canary":
        if not state["production"] or version == state["production"]:
            raise ValueError("Se necesita una versión en producción distinta de la candidata")
        state["canary"] = version
    elif action == "promote":
        if not state["canary"]:
            raise ValueError("No hay canario")
        state.update(previous=state["production"], production=state["canary"], canary=None)
    elif action == "rollback":
        if state["canary"]:  # retira el canario
            state["canary"] = None
        elif state["previous"]:  # revierte una promoción
            state.update(production=state["previous"], previous=state["production"])
        else:
            raise ValueError("Nada que revertir")
    else:
        raise ValueError("Acción desconocida")
