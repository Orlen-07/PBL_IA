# Curva de aprendizaje (v0.2)
Fecha: 2026-12-02. Configuración: model=yolo11n, freeze=0, imgsz=640, lr0=0.0005, epochs=100, batch=16. Reproducir: `tools/hpo.py curve`.

Por pliegue se entrena con un subconjunto de sus grupos de entrenamiento y se evalúa en el pliegue retenido; las predicciones de los 3 pliegues se juntan. Cada celda: promedio (valores de cada repetición). Recall en el τ propio de cada corrida.

| Machetes (grupos) de entrenamiento por pliegue | Corridas | mAP@0.5 `Falla` | Recall `Falla` |
|---|---|---|---|
| 2 | 2 | 0.069 (0.051, 0.087) | 0.234 (0.205, 0.262) |
| 3 | 2 | 0.109 (0.089, 0.130) | 0.328 (0.311, 0.344) |
| 4 | 1 | 0.207 | 0.402 |

Lectura prudente:
- Con 4 grupos solo existe un subconjunto (todos), así que hay una sola corrida; es la de la búsqueda.
- 2 repeticiones por tamaño y 3 pliegues son muy pocas: las diferencias pueden ser azar.
- El punto de 4 grupos es el de la configuración ya seleccionada, por lo que está sesgado al alza frente a los de 2 y 3.
- Con menos grupos hay menos iteraciones por época fija: el efecto de los datos y el del número de pasos se mezclan.
- No permite extrapolar cuántos machetes harían falta.
