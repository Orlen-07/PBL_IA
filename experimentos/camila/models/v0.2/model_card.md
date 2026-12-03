# Tarjeta de modelo — v0.2

> **Demo, sin validación independiente. No usar para aceptar o rechazar piezas.**
> **Las métricas son optimistas:** la configuración se eligió entre 12 mirando estos mismos resultados.

- Modelo: YOLO11n preentrenado en COCO y afinado entero (freeze=0). `best.pt` = copia de `last.pt`, con rutas locales eliminadas.
- SHA-256 de `best.pt`: `fb300a86bf4b53547717c70a22df16b8b28033a4725f5a97fbe1e2a7738fea6f`
- Clases: 0 `Cuchilla`, 1 `Falla`, 2 `Mango`. Solo `Falla` cuenta como defecto.
- Datos: 122 fotos de una sola pieza, 6 grupos (122 cajas `Falla`). `data_hash`: `ec1d91b4718b8e41a2084da6b79008088e7e608945ba39196528b392ff05eaa3`.
- Entrenamiento: imgsz 640, 100 épocas, lr0 0.0005, AdamW, hsv_h 0, semilla 0, batch 16 (ver `args.yaml`). torch 2.11.0+cu128, ultralytics 8.4.225.
- Umbral sugerido: τ = 0.0132 (fuera de pliegue, F2). Es muy bajo y se obtuvo con otros 3 modelos.

## Desempeño (de los modelos de pliegue, no de este archivo)
| Métrica | Valor (IC 95 %) |
|---|---|
| `Falla` precisión | 0.219 [0.089, 0.360] |
| `Falla` recall | 0.402 [0.163, 0.650] |
| `Falla` mAP@0.5 | 0.207 [0.049, 0.452] |
| Sensibilidad por pieza | 1.000 [1.000, 1.000] |
| Sensibilidad por pieza con IoU | 0.833 [0.500, 1.000] |
| Falsas alarmas por vista (proxy, no equivale a piezas OK) | 0.548 [0.444, 0.667] |

## Límites
- Sin validación independiente; sin piezas OK (especificidad, MCC y AUC por pieza desconocidos).
- Selección de hiperparámetros sobre las mismas predicciones.
- Sobreajuste severo: recall de `Falla` 0.996 en entrenamiento contra 0.403 fuera de pliegue.
- Falla casi por completo en algunos machetes (M07_08: 0 aciertos; M03_04: muy pocos). Ver `docs/decisions/005-hpo.md`.
- 39 % de las cajas `Falla` miden menos de 32 px a 640.
- La definición de `Falla` está sin confirmar (`docs/guia_anotacion.md`).
- Ultralytics se distribuye bajo AGPL-3.0: revisar la licencia antes de un uso comercial.

## Confianza calibrada (`calibration.json`)
`confidence` del servicio: p si DEFECTO, 1−p si OK; p = Platt sobre el score máximo de `Falla` de la vista. Ajuste con las predicciones fuera de pliegue de las 122 vistas (80 con `Falla`); regenerar con `tools/calibrate.py`. El score de cada caja queda crudo.

- Depende de la proporción de vistas con `Falla` del demo (80 de 122). En producción la proporción será otra y p quedará sesgada.
- Es aproximada: se ajustó con los modelos de pliegue y el modelo final no es idéntico a ninguno.
- **No es la probabilidad real de que la pieza sea buena o mala.** Se refiere a una vista y a la anotación de este demo.
- p nunca baja de 0.51 (score 0). Por eso un **OK siempre sale con `confidence` menor de 0.49**, y un DEFECTO cerca de τ, con 0.53.
- Mejora poco sobre no mirar la imagen: Brier 0.197 frente a 0.226 de la proporción constante, medido sobre los mismos datos del ajuste.

