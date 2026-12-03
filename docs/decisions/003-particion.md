# 003 — Partición de datos
Fecha: 2026-12-02 · Fase: P3 · Estado: aceptada

Decisión: validación cruzada agrupada k=3 sobre 6 grupos, sin test congelado; el modelo final se entrena con todos los grupos y se declara SIN validación independiente.

Contexto y datos que la motivan: unos 8 machetes estimados, agrupación manual dudosa. Se fusionan M07+M08 y M03+M04 (ante la duda, juntar); M02 y M05 quedan como un grupo cada uno; la foto 0 se queda en M06. Las 12 fotos grupales (índices 121 y 123-133) mezclan piezas: fuera de train/val/test, copiadas a `data/interim/grupales/` solo para demo cualitativa.

| Pliegue (validación) | Grupos | Imágenes | Entrenamiento | Cajas `Falla` | Vistas sin `Falla` |
|---|---|---|---|---|---|
| 0 | M01 + M02 | 38 | 84 | 41 | 16 |
| 1 | M03_04 + M07_08 | 50 | 72 | 41 | 21 |
| 2 | M05 + M06 | 34 | 88 | 40 | 5 |

Reglas:
- La unidad de partición es el grupo (D1).
- Cada imagen no grupal recibe predicción fuera de pliegue, del modelo que no vio su grupo.
- Se evalúan las 15 formas de armar 3 parejas y se elige la de menor diferencia de cajas `Falla` entre pliegues (desempate por número de imágenes). Se equilibran las cajas, no las imágenes.
- No se usa `GroupKFold` de scikit-learn: equilibra muestras, no cajas.
- `data/MANIFEST.csv` guarda `grupo` (original), `grupo_final`, `pliegue` y `sha256_label`; `data/splits.json` guarda la asignación y el hash de esos datos.

Alternativas consideradas:
- Test congelado del 15-20 %: sería 1 grupo, no representativo, y quitaría datos de entrenamiento.
- Dejar un grupo fuera (6 pliegues): más datos por modelo, pero el doble de entrenamientos.
- Partición por foto: fuga (D1).

Justificación: D1 y Lectura 7a (independencia entre entrenamiento y evaluación).

Riesgos y límites:
- Las métricas describen modelos entrenados con 4 grupos, no el modelo final.
- Si dos grupos son en realidad el mismo machete y caen en pliegues distintos, habría fuga que la prueba no detecta.
- Las fotos grupales muestran piezas usadas en entrenamiento: la demo con ellas no es evidencia de generalización.
- El pliegue 2 tiene solo 5 vistas sin `Falla`: el proxy de falsas alarmas se apoya sobre todo en los otros dos.

Pendiente (P4): D10 (early stopping) no puede usar el pliegue que se evalúa, o las predicciones dejan de ser independientes, y el modelo final no tiene validación. Propuesta: número de épocas fijo, definido antes de entrenar.

Cómo se verifica: `python tools/make_splits.py`; `pytest tests/test_splits.py`; `python tools/validate_labels.py`.
