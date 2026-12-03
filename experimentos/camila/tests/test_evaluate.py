"""evaluate.py con datos y predicciones sintéticas (no usa el dataset)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import evaluate as ev  # noqa: E402

GT = (10, 10, 50, 50)  # xyxy


def pred(score, x=10, y=10, w=40, h=40, label="Falla"):
    return {"label": label, "score": score, "bbox": [x, y, w, h]}


def synthetic():
    """6 grupos, cada uno con una vista con Falla y otra sin Falla."""
    truth = {}
    for g in range(6):
        truth[f"{g}a"] = {"group": f"G{g}", "boxes": [("Falla", GT)]}
        truth[f"{g}b"] = {"group": f"G{g}", "boxes": [("Mango", GT)]}
    return truth


def perfect(truth):
    return {n: [pred(0.9, label=c) for c, _ in t["boxes"]] for n, t in truth.items()}


def value(result, key):
    return result["metricas"][key]["valor"]


def test_perfect_predictions():
    truth = synthetic()
    r = ev.evaluate(truth, perfect(truth), n_boot=50)
    for key in ("Falla.precision", "Falla.recall", "Falla.mAP50", "Falla.mAP50_95",
                "Mango.mAP50", "pieza.sensibilidad"):
        assert value(r, key) == pytest.approx(1.0)
    assert value(r, "vista.falsas_alarmas_proxy") == 0.0
    assert value(r, "Cuchilla.mAP50") is None  # sin cajas reales: no definido
    assert r["nota_proxy"] == "proxy, no equivale a piezas OK"
    assert not any(w in k for k in r["metricas"] for w in ("especificidad", "mcc", "auc"))


def test_empty_predictions():
    truth = synthetic()
    r = ev.evaluate(truth, {n: [] for n in truth}, tau=0.5, n_boot=20)
    assert value(r, "Falla.recall") == 0 and value(r, "Falla.mAP50") == 0
    assert value(r, "Falla.precision") is None
    assert value(r, "pieza.sensibilidad") == 0


def test_hand_computed_values():
    truth = synthetic()
    preds = {n: [] for n in truth}
    for g in range(3):
        preds[f"{g}a"] = [pred(0.8)]
    preds["3b"] = [pred(0.9)]  # falsa alarma en una vista sin Falla
    r = ev.evaluate(truth, preds, tau=0.5, n_boot=200)
    assert value(r, "Falla.precision") == pytest.approx(3 / 4)
    assert value(r, "Falla.recall") == pytest.approx(3 / 6)
    assert value(r, "vista.falsas_alarmas_proxy") == pytest.approx(1 / 6)
    assert value(r, "pieza.sensibilidad") == pytest.approx(4 / 6)  # G3 cuenta por la alarma
    assert value(r, "pieza.sensibilidad_con_iou") == pytest.approx(3 / 6)
    low, high = r["metricas"]["Falla.recall"]["ic95"]
    assert low < 0.5 < high


def test_iou_thresholds():
    # IoU = 30/40 = 0.75: acierta en 0.50..0.75 (6 de los 10 umbrales)
    scores, tp = ev.match_image([(0.9, (10, 10, 50, 40))], [GT])
    assert tp[0].sum() == 6


def test_duplicate_detection_is_false_positive():
    _, tp = ev.match_image([(0.9, GT), (0.8, GT)], [GT])
    assert tp[:, 0].tolist() == [True, False]


def test_tau_maximizes_f2():
    truth = synthetic()
    preds = {n: [] for n in truth}
    for g in range(6):
        preds[f"{g}a"] = [pred(0.9 if g < 3 else 0.4)]
        preds[f"{g}b"] = [pred(0.2)]
    assert ev.select_tau(ev.prepare(truth, preds)) == pytest.approx(0.4)


def test_baseline_comparison_and_reproducibility():
    truth = synthetic()
    empty = {n: [] for n in truth}
    a = ev.evaluate(truth, perfect(truth), baseline=empty, n_boot=50, seed=1)
    diff = a["comparacion"]["metricas"]["Falla.recall"]
    assert diff["diferencia"] == 1 and diff["ic95_diferencia"] == [1, 1]
    assert a == ev.evaluate(truth, perfect(truth), baseline=empty, n_boot=50, seed=1)


def test_missing_or_unknown_predictions_fail():
    truth = synthetic()
    with pytest.raises(ValueError):
        ev.evaluate(truth, {}, n_boot=5)
    bad = {n: [pred(0.5, label="falla")] for n in truth}
    with pytest.raises(ValueError):
        ev.evaluate(truth, bad, n_boot=5)


def test_recall_by_box_size():
    big, small = (100, 100, 200, 200), (10, 10, 30, 30)
    truth = {"a": {"group": "G0", "boxes": [("Falla", big), ("Falla", small)]}}
    preds = {"a": [pred(0.9, 100, 100, 100, 100)]}
    r = ev.evaluate(truth, preds, tau=0.5, n_boot=5)
    assert value(r, "Falla.recall_cajas_desde_32px") == 1
    assert value(r, "Falla.recall_cajas_menores_32px") == 0
    # la escala a imgsz 640 cambia la categoría
    truth["a"]["scale"] = 0.25
    r = ev.evaluate(truth, preds, tau=0.5, n_boot=5)
    assert value(r, "Falla.recall_cajas_desde_32px") is None
    assert value(r, "Falla.recall_cajas_menores_32px") == 0.5


def test_coco_baseline_counts_any_class():
    truth = synthetic()
    coco = {n: [pred(0.3, label="knife")] for n in truth}
    r = ev.compare_views(truth, perfect(truth), coco, tau=0.5, n_boot=20)
    m = r["metricas"]
    assert m["vista.falsas_alarmas_proxy"]["coco"]["valor"] == 1
    assert m["vista.falsas_alarmas_proxy"]["modelo"]["valor"] == 0
    assert m["vista.sensibilidad"]["diferencia"] == 0


def test_train_gap():
    truth = synthetic()
    held_out = ("0a", "0b")
    train_preds = {n: v for n, v in perfect(truth).items() if n not in held_out}
    r = ev.train_gap(truth, {n: [] for n in truth}, [train_preds], tau=0.5)
    gap = r["promedio_pliegues"]["Falla.recall"]
    assert gap == {"entrenamiento": 1.0, "fuera_de_pliegue": 0.0, "brecha": 1.0}
    assert r["pliegues"][0]["n_retenidas"] == 2


def test_recall_by_group():
    truth = synthetic()
    preds = {n: [] for n in truth}
    preds["0a"] = [pred(0.9)]
    r = ev.evaluate(truth, preds, tau=0.5, n_boot=5)["recall_falla_por_grupo"]
    assert r["G0"]["total"] == {"aciertos": 1, "cajas": 1, "recall": 1.0}
    assert r["G1"]["total"]["recall"] == 0
