import pytest

import fleet


def test_diez_maquinas_un_canario():
    s = fleet.new_state()
    tiers = [fleet.register(s, f"m{i}") for i in range(10)]
    assert tiers.count("canary") == 1
    assert fleet.register(s, "m0") == tiers[0]
    assert fleet.register(s, "m10") == "canary"


def test_canario_promocion_y_rollback():
    s = fleet.new_state()
    fleet.release(s, "production", "2.0.0")
    fleet.release(s, "canary", "2.1.0")
    assert fleet.desired(s, "canary") == "2.1.0" and fleet.desired(s, "production") == "2.0.0"
    fleet.release(s, "rollback")
    assert fleet.desired(s, "canary") == "2.0.0"
    fleet.release(s, "canary", "2.1.0")
    fleet.release(s, "promote")
    assert fleet.desired(s, "production") == "2.1.0"
    fleet.release(s, "rollback")
    assert fleet.desired(s, "production") == "2.0.0"


def test_canario_sin_produccion():
    with pytest.raises(ValueError):
        fleet.release(fleet.new_state(), "canary", "2.1.0")
