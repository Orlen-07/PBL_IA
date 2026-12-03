# Experimentos de la rama Camila (evidencia, no se usan en el servicio)

Material copiado de la rama `Camila` (commit `9c38a12`, 2026-12-02). El servicio usa el modelo de `03-models/`; nada de esta carpeta se despliega.

## Modelos probados

YOLO11n preentrenado en COCO, clases `Cuchilla`, `Falla`, `Mango`, imgsz 640. Evaluación fuera de pliegue, k=3, particiones por grupo (122 fotos, 6 grupos).

| Modelo | Configuración | Precisión `Falla` | Recall `Falla` | mAP@0.5 `Falla` |
|---|---|---|---|---|
| v0.1 | freeze=10, lr0=0.001 | 0.155 | 0.254 | 0.089 |
| v0.2 | freeze=0, lr0=0.0005 | 0.219 | 0.402 | 0.207 |

## Decisión del equipo

Se conservaron los modelos de la rama `enrique`.

**Al leer las cifras:** no son comparables directamente con las de `report/reporte.md`. Allí se usó una partición 70/30 por foto, imgsz 960 y promedio de 3 semillas; aquí, particiones por grupo e imgsz 640. La partición por foto puede dar cifras optimistas.

## Contenido

- `docs/`: comparación, resultados y decisiones (empezar por `docs/comparacion_modelos.md`).
- `models/`: pesos, argumentos de entrenamiento y métricas.
- `tools/`, `tests/`, `data/`: código y particiones para reproducir. Las fotos no están incluidas.

`docs/ESTADO.md` y `docs/PLAN_PROYECTO.md` describen el repo en un momento anterior.
