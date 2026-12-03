# 002 — Métricas, incertidumbre y umbral
Fecha: 2026-12-02 · Fase: P3 · Estado: aceptada

Decisión: medir a nivel caja por clase, a nivel pieza solo sensibilidad, con IC 95 % por bootstrap por grupo y τ que maximiza F2 de `Falla` (Adenda A; reemplaza en lo que difiera a D6, D7 y D8).

Contexto y datos que la motivan: 122 fotos no grupales, 6 grupos, todos con `Falla`; 0 piezas OK; 122 cajas `Falla`; 42 vistas sin `Falla`.

Métricas:
- Caja, por clase: precisión y recall (IoU ≥ 0.5, score ≥ τ), mAP@0.5 y mAP@[0.5:0.95] (AP interpolado en 101 puntos, sin filtrar por τ). Solo `Falla` cuenta como defecto (D5).
- Pieza: solo sensibilidad = fracción de grupos con al menos una detección `Falla`. Se reporta además `sensibilidad_con_iou` (la detección debe coincidir con una caja real), porque la versión simple se cumple incluso con una detección en el lugar equivocado.
- Proxy: fracción de vistas no grupales sin caja `Falla` con alguna detección `Falla`. Rótulo obligatorio: "proxy, no equivale a piezas OK".
- No se calculan especificidad, MCC ni AUC por pieza.
- IC 95 %: percentiles, 2000 remuestreos de grupos con reemplazo, semilla 0.
- τ: máximo F2 de cajas `Falla` sobre predicciones fuera de pliegue; empate, el τ menor.
- Baseline COCO vs YOLO11n: diferencia y su IC por bootstrap pareado, cada modelo con su τ. Sin pruebas de hipótesis.

Alternativas consideradas:
- Especificidad/MCC/AUC por pieza: requieren piezas OK.
- McNemar y DeLong: necesitan un test único con ambas clases. Wilcoxon/Friedman: 3 pliegues no dan potencia.
- Costo 5:1 y Youden (D7): el costo no está confirmado y Youden necesita especificidad.
- Bootstrap por foto: las fotos del mismo machete no son independientes; daría IC falsamente estrechos.

Justificación: Lectura 7a (IoU/mAP, elección del umbral fuera del test, límites del remuestreo). F2 pesa el recall más que la precisión porque un defecto que escapa cuesta más (D6).

Riesgos y límites:
- Especificidad, MCC y AUC por pieza quedan sin medir: no se sabe cuántas piezas buenas se rechazarían.
- τ y las métricas salen de las mismas predicciones: optimista. El IC trata τ como fijo.
- Los IC serán amplios; con 6 grupos son además poco estables y pueden quedar cortos. Una sensibilidad de 0 o 1 da IC de ancho cero, que no es certeza.
- Cada grupo tiene muchas vistas, así que la sensibilidad por pieza tiende a saturarse en 1.
- El IC no incluye la variación por reentrenar.
- Se juntan scores de 3 modelos distintos; no están calibrados entre sí.
- τ se aplicará al modelo final, cuyos scores pueden diferir de los de los modelos por pliegue.

Baseline COCO (decidido en P4): `yolov8n.pt` original, cualquier clase con score ≥ 0.25 = DEFECTO (imita el servicio actual), comparado por vista; solo ilustrativo. Se añade recall de `Falla` por tamaño de caja (< 32 px a imgsz 640 y el resto) y la brecha entrenamiento contra fuera de pliegue como diagnóstico, sin usarla para elegir.

Cómo se verifica: `tools/evaluate.py`; `tests/test_evaluate.py` (predicciones sintéticas).
