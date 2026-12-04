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


PIEZA = (100, 100, 500, 300, 0.9, 0)       # Cuchilla
MANGO = (500, 100, 700, 300, 0.8, 2)
DENTRO = (150, 150, 200, 200, 0.8, 1)       # Falla sobre la cuchilla
FUERA = (600, 600, 650, 650, 0.7, 1)        # Falla sobre el fondo (agujero del estante)


def test_falla_fuera_de_la_pieza_se_descarta():
    verdict, conf, dets, top = postprocess([PIEZA, MANGO, FUERA], NAMES, 0.25)
    assert (verdict, dets) == ("OK", []) and top == 0.0 and conf == 1.0


def test_falla_dentro_se_conserva_y_la_de_fondo_no():
    verdict, conf, dets, _ = postprocess([PIEZA, DENTRO, FUERA], NAMES, 0.25)
    assert verdict == "DEFECTO" and conf == 0.8 and len(dets) == 1
    assert dets[0]["bbox"] == [150, 150, 50, 50]


def test_falla_sobre_el_mango_cuenta():
    assert postprocess([PIEZA, MANGO, (550, 150, 600, 200, 0.6, 1)], NAMES, 0.25)[0] == "DEFECTO"


def test_falla_en_el_borde_de_la_pieza():
    # 60 % de la caja dentro de la cuchilla: se conserva; 20 %: se descarta
    assert postprocess([PIEZA, (80, 150, 130, 200, 0.7, 1)], NAMES, 0.25)[0] == "DEFECTO"
    assert postprocess([PIEZA, (60, 150, 110, 200, 0.7, 1)], NAMES, 0.25)[0] == "OK"


def test_sin_partes_se_conservan_las_cajas():
    # si el modelo no ve la pieza no hay referencia: mejor una falsa alarma que perder un defecto
    assert postprocess([FUERA], NAMES, 0.25)[0] == "DEFECTO"
    debil = (100, 100, 500, 300, 0.10, 0)  # parte con puntaje bajo no cuenta
    assert postprocess([debil, FUERA], NAMES, 0.25)[0] == "DEFECTO"


def test_require_part_se_puede_apagar():
    assert postprocess([PIEZA, FUERA], NAMES, 0.25, require_part=False)[0] == "DEFECTO"
