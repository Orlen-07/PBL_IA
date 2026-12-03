from app.detector import postprocess

NAMES = {0: "Cuchilla", 1: "Falla", 2: "Mango"}


def test_partes_no_son_defectos():
    verdict, conf, dets, top = postprocess([(0, 0, 9, 9, 0.99, 0), (0, 0, 5, 5, 0.98, 2)], NAMES, 0.25)
    assert (verdict, conf, dets, top) == ("OK", 1.0, [], 0.0)


def test_falla_sobre_umbral():
    verdict, conf, dets, _ = postprocess([(10, 20, 40, 60, 0.4, 1), (0, 0, 2, 2, 0.8, 1)], NAMES, 0.25)
    assert verdict == "DEFECTO" and conf == 0.8
    assert dets[1]["bbox"] == [10, 20, 30, 40]


def test_falla_bajo_umbral():
    verdict, conf, dets, top = postprocess([(0, 0, 2, 2, 0.2, 1)], NAMES, 0.25)
    assert verdict == "OK" and dets == [] and top == 0.2 and conf == 0.8
