# Estado del repo: PC10 IMACASA (rama Camila, commit 022263c; revisión estática)
**Resumen**
1. Hay API FastAPI con /health, /info, /predict, Basic y Bearer, Docker, scripts de túnel y una UI aparte (simulada).
2. `03-models/best.pt` es un YOLOv8n genérico de COCO (80 clases): **no detecta defectos de machete**.
3. No hay entrenamiento propio en el repo (ni runs, dataset, data.yaml, script o notebook).
4. "falla" y "Mango" no aparecen en ninguna rama ni en `names`; "cuchilla" solo en comentarios y README.
5. Bloqueantes para la demo: modelo, `API_PASS` sin generar, sin `.env.example`. No se ejecutaron tests, Docker ni túnel.

| Área | Hecho | Falta / problema |
|---|---|---|
| API | `05-mock-service/app/main.py:56-95` | `main(1).py` es la versión vieja duplicada; /docs y / quedan abiertos |
| Auth | Basic y Bearer, `main.py:40-53` | Basic se desactiva sin `API_PASS` (`:43`); el script solo genera `INFO_TOKEN` (`scripts/common.ps1:92-118`) |
| Modelo | `detector.py` + best.pt COCO | Modelo de defectos, métricas, dataset |
| Docker | `Dockerfile`, `compose.yaml` | Dependencias sin fijar; `.env.example` borrado en 022263c (README:18 aún lo usa) |
| CI | Nada (el commit dice "CI") | No hay `.github/` ni otro pipeline |
| Tests | `tests/test_contract.py` (8) | `tests/test_api.py` es del mock viejo y fallaría (`/docs` 404, claves exactas); `pyproject.toml` no incluye pillow, multipart ni ultralytics |
| UI | Demo `app/static/index.html`; `01-ui/` (React + backend, datos simulados) | No vi que `01-ui` llame a /predict (no revisado a fondo) |
| Repo | | El `.gitignore` raíz es **un JPEG** (38 KB, desde 94cc7ba): no ignora nada |
## Modelo y entrenamiento (comentarios a y c)
- Detección (`DetectionModel`, cabeza `Detect`), YOLOv8n (depth 0.33, width 0.25), nc=80, `names` COCO (0 person … 43 knife … 79 toothbrush). 6 549 796 bytes. En **git normal** (ni LFS ni ignorado).
- Metadatos (leídos sin ultralytics, que no está instalado): `train_args` = `yolov8n.yaml`, `coco.yaml`, epochs 500, imgsz 640, batch 16, SGD; fecha 2022-12-30. Parece el `yolov8n.pt` oficial (inferencia mía por nombres, fecha y tamaño). Es la configuración de COCO, **no del equipo**.
- mAP50, mAP50-95, precision, recall, imágenes train/val y partición (foto o machete): **no hay datos** en el repo.
- Comentario a: confirmado, hace falta otro modelo; no implica decidir aquí cómo obtenerlo. Preguntar si alguien tiene runs fuera del repo.
## Clases y veredicto (comentario b)
- `grep -rniE "cuchilla|falla|mango"`: `01-ui/assets-gen/build_seed.py:97`, `01-ui/assets-gen/procedural.py:262`, `README.md:59` y `:139`. Ninguno es lógica de inferencia.
- Veredicto (`detector.py:14-31`): **cualquier caja de cualquier clase** con score >= 0.25 (`DEFECT_THRESHOLD`) = DEFECTO. No filtra por "falla". Con COCO, detectar "knife" o "person" daría DEFECTO.
- Si el modelo trae `cuchilla`, `falla`, `Mango` y las dos partes se anotan en piezas buenas, **todo saldría DEFECTO**. Hay que filtrar en `detector.py` las clases de defecto (p. ej. solo `falla`). Confirmar el significado de cada clase.
- Archivos si cambian nombres o número: `detector.py` (filtro), `main.py:23` o `.env` (`MODEL_NAME`), `tests/test_contract.py` (usa "oxido"; añadir caso de pieza buena con partes detectadas). El número de clases se lee del modelo.
- Modo: por defecto **a** (`main.py:19`). La forma de b y c está implementada, pero hoy ningún modo cumple funcionalmente.
## API frente al contrato
- /health correcto. /info: 401 sin credenciales; devuelve team/equipo, station/estacion, version, mode/modo, model/modelo, timestamp (`main.py:61-67`).
- /predict: `verdict, confidence, mode, [detections], image_size, inference_ms` coincide (`:70-90`). `bbox` = [x,y,w,h]; `label` solo en c.
- Detalles: en OK, confidence = 1 − mayor score bajo el umbral; `inference_ms` no incluye la carga perezosa del modelo (la 1.ª petición será lenta); /health da 200 aunque falte el modelo (/predict daría 503); no se aplica orientación EXIF (cajas y tamaño pueden salir girados con fotos de celular).
- Pruebas de contrato: usan detector falso; no prueban el modelo real ni el umbral.
## Docker y túnel
- `python:3.12-slim` (pyproject pide >=3.13); instala torch y torchvision **CPU** (pesado, sin CUDA) más ultralytics. Usuario no root. Modelo montado desde `../03-models` como solo lectura. Puerto en 127.0.0.1:8000.
- Túnel: ngrok con dominio fijo (`run-tunnel.ps1:3`) a 127.0.0.1:8000; respaldo cloudflared con URL aleatoria (`:25-46`). Requiere authtoken de ngrok.
## Seguridad
- No vi `.env`, llaves ni tokens reales versionados (búsqueda por nombres y patrones, no un escáner completo).
- `01-ui/backend/app/config.py:7,15-17`: valores por defecto en código para el secreto JWT y las contraseñas de usuarios; no exponer esa UI sin cambiarlos.
- `scripts/start-all.ps1:194` y `run-docker.ps1:90` imprimen el token en pantalla (cuidado al proyectar). Con `.gitignore` raíz roto, revisar antes de `git add`.
## Qué tendría que pasar para reemplazar best.pt
- [ ] Checkpoint Ultralytics de **detección** `.pt` (el código usa `r.boxes`; segmentación también las trae), con `names` acordados y documentados.
- [ ] Definir qué clases significan defecto y filtrarlas en `detector.py`.
- [ ] Ruta `03-models/best.pt` (en el contenedor `/models/best.pt`); `IMGSZ` igual al de entrenamiento; ajustar `DEFECT_THRESHOLD` con validación.
- [ ] `.env`: `MODE`, `MODEL_NAME`, `MODEL_VERSION`, `API_USER`, `API_PASS`, `INFO_TOKEN`.
- [ ] Entregar args.yaml, results.csv, métricas por clase, conteos train/val y partición **por machete**.
- [ ] Versión de ultralytics compatible con la del entrenamiento (fijarla); reiniciar el contenedor (cachea el modelo).
- [ ] Validar: tests de contrato; /info con Basic y Bearer; /predict con fotos reales OK y DEFECTO en el modo elegido, local y por túnel; revisar bbox, tiempos y fotos giradas.
## 5 siguientes pasos (🔴 = crítico para la prueba en vivo)
1. 🔴 Conseguir o localizar el modelo de defectos y su evidencia de entrenamiento.
2. 🔴 Filtrar las clases de defecto en `detector.py` y probar el caso de pieza buena.
3. 🔴 Crear `.env` completo (incluido `API_PASS`) y restaurar `.env.example`.
4. 🔴 Ensayo completo: build, modelo cargado, calentamiento, túnel y fotos reales.
5. Limpiar: `.gitignore`, `main(1).py`, `test_api.py`, README, versiones fijadas y CI.
