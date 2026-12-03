# Resultados fuera de pliegue (modelo base, v0.1)

Fecha: 2026-12-02. 122 imágenes no grupales, 6 grupos, k=3. Fuente: `models/v0.1/metrics.json`.
τ = 0.0115 (máximo F2 de cajas `Falla`; optimista). IC 95 % por bootstrap de grupo: amplios y poco estables.
Estos números describen los modelos de cada pliegue (4 grupos), **no** el modelo final.

## Por clase (cajas, IoU 0.5)
| Clase | Precisión | Recall | mAP@0.5 | mAP@[0.5:0.95] |
|---|---|---|---|---|
| Falla | 0.155 [0.073, 0.289] | 0.254 [0.146, 0.385] | 0.089 [0.031, 0.193] | 0.033 [0.012, 0.078] |
| Cuchilla | 0.350 [0.262, 0.463] | 0.891 [0.722, 0.991] | 0.817 [0.634, 0.933] | 0.575 [0.441, 0.683] |
| Mango | 0.453 [0.388, 0.577] | 0.782 [0.722, 0.846] | 0.714 [0.636, 0.798] | 0.451 [0.412, 0.515] |

`Falla` en τ: 31 aciertos, 169 falsos positivos, 91 cajas perdidas.

## Recall de `Falla` por tamaño de caja (a imgsz 640)
| Tamaño | Recall |
|---|---|
| < 32 px (47 cajas) | 0.234 [0.119, 0.333] |
| ≥ 32 px (75 cajas) | 0.267 [0.152, 0.448] |

## Pieza y vista
| Métrica | Valor |
|---|---|
| Sensibilidad por pieza | 1.000 [1.000, 1.000] |
| Sensibilidad por pieza con IoU | 1.000 [1.000, 1.000] |
| Sensibilidad por vista (80 vistas con `Falla`) | 0.787 [0.655, 0.908] |
| Falsas alarmas por vista, 42 vistas (proxy, no equivale a piezas OK) | 0.476 [0.323, 0.591] |

La sensibilidad por pieza está saturada: 6 de 6 grupos, con muchas vistas cada uno. El IC de ancho cero no es certeza.

## Baseline COCO (ilustrativo)
`yolov8n.pt` original; cualquier clase con score ≥ 0.25 = DEFECTO. Se compara por vista; no tiene clase `Falla`, así que no hay métricas por caja.

| Métrica | v0.1 | COCO | Diferencia (IC 95 % pareado) |
|---|---|---|---|
| Sensibilidad por vista | 0.787 [0.655, 0.908] | 0.525 [0.404, 0.640] | +0.262 [0.186, 0.407] |
| Falsas alarmas por vista (proxy, no equivale a piezas OK) | 0.476 [0.323, 0.591] | 0.333 [0.059, 0.545] | +0.143 [-0.018, 0.355] |
| Sensibilidad por pieza | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | +0.000 [0.000, 0.000] |

## Sobreajuste: entrenamiento contra fuera de pliegue
Promedio de los 3 pliegues, mismo τ y `conf`. Solo diagnóstico: no se usó para elegir nada.

| Clase y métrica | Entrenamiento | Fuera de pliegue | Brecha |
|---|---|---|---|
| Cuchilla precision | 0.638 | 0.352 | +0.286 |
| Cuchilla recall | 1.000 | 0.887 | +0.113 |
| Cuchilla mAP50 | 0.998 | 0.825 | +0.173 |
| Cuchilla mAP50_95 | 0.882 | 0.586 | +0.296 |
| Falla precision | 0.481 | 0.193 | +0.287 |
| Falla recall | 1.000 | 0.254 | +0.746 |
| Falla mAP50 | 0.995 | 0.115 | +0.880 |
| Falla mAP50_95 | 0.675 | 0.044 | +0.631 |
| Mango precision | 0.749 | 0.487 | +0.262 |
| Mango recall | 1.000 | 0.784 | +0.216 |
| Mango mAP50 | 1.000 | 0.719 | +0.281 |
| Mango mAP50_95 | 0.913 | 0.461 | +0.453 |

| Pliegue | `Falla` recall (entren. / fuera) | `Falla` mAP@0.5 (entren. / fuera) |
|---|---|---|
| 0 | 1.000 / 0.366 | 0.999 / 0.194 |
| 1 | 1.000 / 0.122 | 0.993 / 0.020 |
| 2 | 1.000 / 0.275 | 0.993 / 0.131 |

## Variante `freeze=0`, `lr0=0.0005` (descriptiva)
Mismos pliegues; τ propio = 0.0132. No reemplaza a v0.1: la base se fijó antes de ver resultados y elegir aquí sumaría optimismo.

| Métrica | Base | freeze=0 | Diferencia (IC 95 % pareado) |
|---|---|---|---|
| Falla precision | 0.155 | 0.219 | +0.064 [0.017, 0.102] |
| Falla recall | 0.254 | 0.402 | +0.148 [0.017, 0.278] |
| Falla mAP50 | 0.089 | 0.207 | +0.117 [0.009, 0.288] |
| Falla mAP50_95 | 0.033 | 0.063 | +0.030 [-0.004, 0.088] |
| Cuchilla mAP50 | 0.817 | 0.820 | +0.003 [-0.055, 0.045] |
| Mango mAP50 | 0.714 | 0.631 | -0.083 [-0.237, 0.130] |
| Sensibilidad por vista | 0.787 | 0.825 | +0.037 |
| Falsas alarmas (proxy, no equivale a piezas OK) | 0.476 | 0.548 | +0.071 |
| Sensibilidad por pieza con IoU | 1.000 | 0.833 | -0.167 |

## Tiempos (RTX 5060 Laptop)
| Corrida | Segundos |
|---|---|
| base/fold0 | 116 |
| base/fold1 | 68 |
| base/fold2 | 74 |
| base/final | 102 |
| freeze0/fold0 | 155 |
| freeze0/fold1 | 129 |
| freeze0/fold2 | 122 |
| Total base / variante | 359 / 406 |

## v0.2: recall de `Falla` por grupo en las dos particiones
Aciertos/cajas, cada corrida en su propio τ (F2). Original: `005-hpo.md`.

| Partición | τ | M01 | M02 | M03_04 | M05 | M06 | M07_08 | Total |
|---|---|---|---|---|---|---|---|---|
| Original | 0.0132 | 18/23 | 7/18 | 3/30 | 7/23 | 14/17 | 0/11 | 0.402 |
| Alternativa | 0.0143 | 9/23 | 6/18 | 9/30 | 4/23 | 14/17 | 2/11 | 0.361 |

Frente a la original, M01 baja a la mitad y M03_04 sube de 3 a 9: el resultado por grupo depende mucho de con qué grupos se entrena; solo M06 se mantiene.

## Proxy de falsas alarmas restringido (14 vistas no grupales con caja `Mango` y sin `Falla`)
| Modelo | Vistas con alarma | Proxy (IC 95 % bootstrap por grupo) |
|---|---|---|
| v0.2 (τ = 0.0132) | 10/14 | 0.714 [0.467, 1.000] |
| v0.1 (τ = 0.0115) | 11/14 | 0.786 [0.571, 1.000] |

Por grupo (v0.2): M01 4/4, M02 0/1, M03_04 3/6, M06 2/2, M07_08 1/1; M05 no tiene vistas de este tipo. Es más alto que el proxy sobre las 42 vistas sin `Falla` (0.548 en v0.2). Sigue **sin equivaler a piezas OK**, y 14 vistas son muy pocas.
