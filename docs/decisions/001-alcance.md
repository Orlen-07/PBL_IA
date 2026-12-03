# 001 — Alcance del detector (Gate G1)
Fecha: 2026-12-02 · Fase: P1 · Estado: aceptada (decisión del equipo)

Decisión: modo b / Track A (YOLO11n, cajas de `Falla`) con el protocolo reducido de la Adenda A del plan, declarado como demo no validado.

Motivo: no hay más fotos. El Gate G1 ordena detenerse (`n_ok_machetes = 0` < 10); el equipo, consultado, decide continuar porque el modo b usa las anotaciones existentes y permite mostrar el flujo de extremo a extremo.

Contexto y datos que la motivan: 134 fotos, unos 8 machetes físicos, `n_ok_machetes = 0`, `n_def_machetes = 8`, 225 cajas `Falla` (122 en fotos de una sola pieza). Tras fusionar grupos dudosos quedan 6 grupos. Detalle en `../dataset_audit.md`.

Alternativas consideradas:
- Modo b por la regla de cajas: no se cumple completa (225 ≥ 40, pero 8 < 12 machetes con defecto).
- Modo a, clasificador pieza OK/defecto: no hay piezas OK para entrenar ni evaluar.
- Track B (anomalías): requiere piezas OK; las fotos "sin Falla" de piezas defectuosas no son equivalentes.
- Conseguir más datos (≥10 machetes OK y ≥4 defectuosos adicionales): era lo correcto, pero no es posible.
- Modo c: descartado (D2); solo existe una clase de defecto.

Justificación: la heurística del plan (sección 4) y D1: con tan pocas piezas no hay test independiente representativo; se usa validación cruzada agrupada (`003-particion.md`).

Limitaciones:
- No hay piezas OK: especificidad, MCC y AUC a nivel pieza no se pueden estimar, ni se sabe cuántas piezas buenas rechazaría el sistema.
- Sin test independiente; el modelo final no tiene validación propia y el umbral resulta optimista.
- 6 grupos: intervalos de confianza muy amplios.
- Agrupación manual con confianza media o baja; un grupo puede contener más de un machete físico.
- El modelo puede aprender fondo, iluminación o tipo de machete.
- No es apto para decidir en producción.

Cómo se verifica: `python tools/audit_dataset.py` y luego `python tools/make_splits.py`; `data/MANIFEST.csv`; `tools/machete_groups.csv`.
