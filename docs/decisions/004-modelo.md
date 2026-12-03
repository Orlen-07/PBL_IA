# 004 — Modelo v0.1
Fecha: 2026-12-02 · Fase: P4 · Estado: aceptada la configuración; Gate G2: el equipo pidió un HPO acotado antes de entregar (`005-hpo.md`; v0.2 sustituye a v0.1, que queda como referencia)

Decisión: v0.1 = `yolo11n.pt` afinado con los 6 grupos, épocas fijas y último checkpoint; **sin validación independiente**.

Configuración (valores iniciales del equipo, no optimizados): epochs=100, imgsz=640, batch=16, seed=0, deterministic=True, freeze=10 (Lectura 3: las capas tempranas son generales), AdamW, lr0=0.001, hsv_h=0.0 (no alterar el tono del óxido), resto de aumentación por defecto de Ultralytics y solo en train. torch 2.11.0+cu128, ultralytics 8.4.225.

**Desviación de D10:** sin early stopping (`val=False`, `patience=0`, se usa `last.pt`). No hay datos de validación que no se usen para evaluar; usar el pliegue retenido invalidaría las predicciones fuera de pliegue (Nielsen: el early stopping necesita esos datos). El `val` de `data.yaml` apunta al propio entrenamiento.

imgsz: regla fijada de antemano (960 si la mediana de sqrt(área) de `Falla` a 640 es menor de 32 px). Mediana en las 122 fotos no grupales: 41.1 px, así que 640. Con las grupales sería 25.0 px; no entran en la regla porque no se entrena ni evalúa con ellas.

Datos y resultado: 122 fotos, 6 grupos. Fuera de pliegue, `Falla`: precisión 0.155, recall 0.254, mAP@0.5 0.089; en entrenamiento el recall es 1.000. Detalle en `../resultados_oof.md`.

Alternativas consideradas:
- Variante freeze=0, lr0=0.0005: mejor en `Falla` (mAP@0.5 0.207, recall 0.402), peor en `Mango`. No se adopta automáticamente: elegirla mirando fuera de pliegue es selección sobre los mismos datos. Si el equipo la adopta, debe declararlo y entrenar su modelo final.
- yolov8n.pt como base: solo era respaldo; no hizo falta.
- HPO (P5): no ejecutado.

Limitaciones:
- Sobreajuste severo: el modelo memoriza sus imágenes y generaliza poco a un grupo nuevo.
- 47 de 122 cajas `Falla` (39 %) quedan por debajo de 32 px a imgsz 640.
- τ = 0.0115 es muy bajo: los scores de `Falla` en piezas no vistas son bajos. En el servicio, `confidence` (D5) de un DEFECTO se verá muy pequeña (revisar en P6). El modelo final puede puntuar distinto que los modelos de pliegue.
- Sin piezas OK ni test independiente. No apto para producción.
- `deterministic=True` no garantiza resultados idénticos en otro equipo.
- Las corridas se hicieron con el código aún sin commit (`b94f72a-dirty` en `runs/registry.csv`).

Gate G2 (recomendación): el recall de `Falla` no es utilizable para inspección. Entregar como demo honesto, documentar el fallo y priorizar P6-P11; omitir P5.

Cómo se verifica: `.venv-train/Scripts/python tools/train_cv.py`; `python tools/evaluate.py ...`; `runs/registry.csv` (local); `../resultados_oof.md`.
