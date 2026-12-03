# 001 — Alcance del detector (Gate G1)
Fecha: 2026-12-02 · Fase: P1 · Estado: propuesta (pendiente de confirmación del equipo)

Decisión: el Gate G1 ordena detenerse (n_ok_machetes = 0 < 10); se propone un demo en modo b (cajas de `Falla`) declarado como no validado.

Contexto y datos que la motivan: 134 fotos, unos 8 machetes físicos, 8 con al menos una caja `Falla`, 0 sin ninguna; 225 cajas `Falla` (122 en fotos de una sola pieza). Detalle en `../dataset_audit.md`.

Alternativas consideradas:
- Modo b por la regla de cajas: no se cumple completa (225 ≥ 40, pero 8 < 12 machetes con defecto).
- Modo a, clasificador pieza OK/defecto: no hay piezas OK para entrenar ni evaluar.
- Track B (anomalías): requiere piezas OK; usar fotos "sin Falla" de piezas defectuosas no es equivalente.
- Conseguir más datos (≥10 machetes OK y ≥4 defectuosos adicionales): es lo correcto si hay acceso a tiempo.
- Modo c: descartado (D2); solo existe una clase de defecto.

Propuesta: Track A (YOLO11n) con las cajas `Falla`, partición por machete (D1) y validación dejando un machete fuera; las fotos grupales quedan fuera de los splits porque mezclan piezas. `DEFECT_CLASSES=Falla` (respetar mayúscula del dataset).

Justificación: la heurística del plan (sección 4) y D1: con 8 piezas no hay un test independiente representativo. El modo b aprovecha las anotaciones existentes y permite mostrar el flujo de extremo a extremo.

Riesgos y límites: la especificidad, el MCC y el AUC a nivel pieza no se pueden estimar sin piezas OK; las métricas de caja tendrán intervalos muy amplios; el modelo puede aprender fondo, iluminación o tipo de machete. No es apto para decidir en producción. La agrupación es manual y de confianza media o baja; separar grupos dudosos no daría piezas OK.

Cómo se verifica: `python tools/audit_dataset.py`, `data/MANIFEST.csv`, revisión de `tools/machete_groups.csv` por el equipo.
