# Comparación de modelos de `Falla` (PC10)
Fecha: 2026-12-02. Cifras fuera de pliegue: 122 fotos de una pieza, 6 grupos, k=3. Usar los pliegues de `data/splits.json`.

**v0.2:** yolo11n (preentrenado en COCO), freeze=0, imgsz 640, lr0 0.0005, 100 épocas, batch 16, semilla 0, ultralytics 8.4.225. AdamW, hsv_h 0, sin early stopping. **v0.1 (base):** igual, con freeze=10 y lr0 0.001.

## Cajas, IoU 0.5 (IC 95 % bootstrap por grupo)
Precisión y recall en el τ de cada modelo.

| Clase | Modelo | Precisión | Recall | mAP@0.5 |
|---|---|---|---|---|
| Falla | v0.2 | 0.219 [0.089, 0.360] | 0.402 [0.163, 0.650] | 0.207 [0.049, 0.452] |
| Falla | v0.1 | 0.155 [0.073, 0.289] | 0.254 [0.146, 0.385] | 0.089 [0.031, 0.193] |
| Cuchilla | v0.2 | 0.346 [0.260, 0.489] | 0.891 [0.750, 0.981] | 0.820 [0.660, 0.931] |
| Cuchilla | v0.1 | 0.350 [0.262, 0.463] | 0.891 [0.722, 0.991] | 0.817 [0.634, 0.933] |
| Mango | v0.2 | 0.423 [0.341, 0.550] | 0.690 [0.529, 0.896] | 0.631 [0.454, 0.858] |
| Mango | v0.1 | 0.453 [0.388, 0.577] | 0.782 [0.722, 0.846] | 0.714 [0.636, 0.798] |

## Nivel vista
COCO = `yolov8n.pt` original; cualquier clase con score ≥ 0.25 = DEFECTO. No tiene clase `Falla`: no hay métricas por caja.

| Modelo | Sensibilidad (80 vistas con `Falla`) | Falsas alarmas, proxy (42 vistas sin caja `Falla`) |
|---|---|---|
| v0.2 | 0.825 [0.774, 0.892] | 0.548 [0.444, 0.667] |
| v0.1 | 0.787 [0.655, 0.908] | 0.476 [0.323, 0.591] |
| COCO | 0.525 [0.404, 0.640] | 0.333 [0.059, 0.545] |

El proxy **no equivale a piezas OK**.

## Recall de `Falla` por grupo (aciertos/cajas)
| Modelo | M01 | M02 | M03_04 | M05 | M06 | M07_08 |
|---|---|---|---|---|---|---|
| v0.2 | 18/23 | 7/18 | 3/30 | 7/23 | 14/17 | 0/11 |
| v0.1 | 10/23 | 5/18 | 4/30 | 3/23 | 8/17 | 1/11 |

**τ:** el que maximiza F2 de cajas `Falla` (IoU 0.5) sobre las predicciones fuera de pliegue; empate, el menor. v0.2: 0.0132; v0.1: 0.0115. Es optimista: se elige y se evalúa con los mismos datos.

## Regla de decisión
1. Gana el mayor mAP@0.5 de `Falla` fuera de pliegue.
2. En empate, mayor recall de `Falla`; después, mayor F2 (cada modelo en su τ).
3. Condición: el mAP@0.5 de `Cuchilla` y de `Mango` no empeora frente a v0.2 (0.820 y 0.631).

## Evaluar otro CSV
Formato de `ejemplo_predicciones_oof.csv` (píxeles de la imagen original, conf=0.001, predicciones fuera de pliegue). Desde la raíz, con numpy y el dataset en `data/raw/`; una imagen sin filas cuenta como sin detecciones. La salida `comparacion` es otro menos v0.2.
```
python -c "import sys,csv,json;sys.path.insert(0,'tools');import evaluate as e;P={n:[] for n in e.load_ground_truth()[0]};[P[r['imagen']].append({'label':r['clase'],'score':float(r['score']),'bbox':[float(r[k]) for k in 'xywh']}) for r in csv.DictReader(open(sys.argv[1]))];json.dump(P,open(sys.argv[2],'w'))" docs/ejemplo_predicciones_oof.csv data/interim/v02.json
# repetir la línea anterior cambiando las rutas finales por: otro.csv data/interim/otro.json
python tools/evaluate.py data/interim/otro.json --baseline data/interim/v02.json --out data/interim/resultado.json
```

## Limitaciones
- Sin test independiente y solo 6 grupos: IC amplios y poco estables.
- v0.2 se eligió entre 12 configuraciones con estas mismas predicciones: sus cifras son optimistas.
- Sin piezas OK. La definición de `Falla` sigue sin confirmar.
- Son métricas de los modelos de pliegue, no del modelo final.

Figuras en `figuras/`: `recall_por_grupo.png`, `busqueda_12_configs.png`, `ejemplos_v02.png` (blanco: verdad; rojo: predicción `Falla` ≥ τ) y `ejemplos_lista.csv` (mismas fotos para el otro modelo).
