# Tarjeta de modelo — v0.1

> **Demo, sin validación independiente. No usar para aceptar o rechazar piezas.**

- Modelo: YOLO11n, preentrenado en COCO y afinado (freeze=10). Archivo `best.pt` = copia de `last.pt` (no es un "mejor" por validación).
- SHA-256 de `best.pt`: `747bc2e0d750589d6e5900ea406509e85b8e836dd09417988fafc6f0fec2662f`
- Clases: 0 `Cuchilla`, 1 `Falla`, 2 `Mango`. Solo `Falla` cuenta como defecto.
- Datos: 122 fotos de una sola pieza, 6 grupos (122 cajas `Falla`); 12 grupales excluidas. `data_hash`: `ec1d91b4718b8e41a2084da6b79008088e7e608945ba39196528b392ff05eaa3`.
- Entrenamiento: ver `args.yaml`. imgsz 640, 100 épocas, semilla 0. torch 2.11.0+cu128, ultralytics 8.4.225, RTX 5060 Laptop.
- Umbral sugerido: τ = 0.0115 (fuera de pliegue, F2; optimista y obtenido con otros 3 modelos).

## Desempeño (de los modelos de pliegue, no de este archivo)
`Falla`: precisión 0.155 [0.073, 0.289], recall 0.254 [0.146, 0.385], mAP@0.5 0.089 [0.031, 0.193].
Falsas alarmas por vista (proxy, no equivale a piezas OK): 0.476 [0.323, 0.591].

## Límites
- Sin validación independiente; sin piezas OK (especificidad, MCC y AUC por pieza desconocidos).
- Sobreajuste severo.
- 39 % de las cajas `Falla` miden menos de 32 px a 640.
- Pocas piezas, un solo origen de fotos: puede depender de fondo, luz o tipo de machete.
- La definición de `Falla` está sin confirmar (`docs/guia_anotacion.md`).
- Ultralytics se distribuye bajo AGPL-3.0: revisar la licencia antes de un uso comercial.
