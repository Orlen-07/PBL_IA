# PLAN_PROYECTO.md — Inspección de montaje de machetes (PC10, IMACASA)

> Archivo de instrucciones para Claude Code. Léelo completo UNA vez, luego ejecuta **una fase a la vez**.
> Rama de trabajo: `Camila`. Nunca hagas push a `main`. Un commit por fase.
> Si algo de este plan choca con la realidad del repo, **no improvises**: aplica la regla de contingencia de la fase o detente en el punto de control (🛑) y reporta.

---

## 0. Reglas de trabajo para Claude Code

**Ahorro de tokens (hay ~1 día y presupuesto limitado)**
- Modelo recomendado: **Sonnet 5.5, esfuerzo bajo/medio**. Opus solo en P3 (protocolo de evaluación) o tras dos intentos fallidos de depurar algo.
- Al terminar cada fase: resume en ≤10 líneas, marca el checklist de la sección 10, haz commit y recomienda al usuario `/clear`. La fase siguiente se retoma leyendo solo su sección.
- Usa `rg`/`grep` antes de abrir archivos. Salidas de comandos largas: `| tail -n 25`. No imprimas logs de entrenamiento completos.
- No abras imágenes ni pesos salvo que la fase lo pida. Para inspeccionar imágenes usa scripts que impriman estadísticas.

**Seguridad e higiene**
- `data/raw/`, `.env`, `runs/`, `*.zip`, `mlruns/` jamás se versionan. Antes de cualquier `git add -A` ejecuta `git status --short | head -30`.
- Nunca imprimas tokens ni contraseñas en pantalla (el proyecto se proyectará en vivo). Corregir los scripts que lo hacen (P0).
- El zip del dataset es **no confiable**: `unzip -l` primero; rechaza rutas con `..` o absolutas.

**Idioma**: documentación y reportes en español; código y mensajes de commit en inglés o español, pero consistente.

**Principio rector del curso**: *toda decisión (métrica, modelo, umbral, número) se justifica.* Cada decisión relevante se registra en `docs/decisions/NNN-titulo.md` con la plantilla de la sección 9. Sin entrada de decisión, no se considera hecha.

---

## 1. Contexto y objetivo

Proyecto final de Ingeniería de la IA para **IMACASA** (machetes, cuchillos). Nos concentramos en la **estación PC10 – Montaje** (unión hoja-cacha, remaches). Entregable: **servicio de inferencia en Docker** + **plan de desarrollo** (reporte PDF ≤25 pp) + repo + prueba en vivo con túnel público. El modelo es un demo: se evalúa que el flujo completo funcione de extremo a extremo y que el análisis sea honesto, no que el modelo sea excelente. Hay que "vender el producto" a IMACASA.

**Contrato de la API (fijo)**
- `GET /health` → 200 `{"status":"ok"}` (sin auth)
- `GET /info` → 401 sin credenciales; con credenciales 200 + JSON: equipo, estación, versión, modo (a/b/c), modelo, timestamp (añadimos `model_version`, `data_hash`)
- `POST /predict` (auth, multipart campo `file`) →
  `{"verdict":"OK"|"DEFECTO","confidence":0-1,"mode":"a"|"b"|"c","detections":[{"bbox":[x,y,w,h],"score":0-1,"label":"..."}],"image_size":[w,h],"inference_ms":float}`
  `detections` solo en modos b/c; `label` solo en c; `bbox` = esquina sup-izq, ancho, alto, en píxeles.
- Auth: aceptar **Basic y Bearer** (la Entrega 2 prueba con `curl -u`, el CP1 usó Bearer).

**Rúbrica (100 pts)**: API Docker 20 · Demo visión 15 · MLOps (CI/CD + reentrenamiento) 20 · Plan 6 meses 15 · Esquema de planta 10 · Estimación de datos 10 · Arquitectura 3 estaciones 5 · Calidad reporte/repo 5.

---

## 2. Estado de partida (de `docs/ESTADO.md`, commit 022263c)

- Hay API FastAPI (`05-mock-service/app/main.py`) con los 3 endpoints, Basic+Bearer, Docker, scripts de túnel (ngrok fijo, cloudflared respaldo) y una UI simulada (`01-ui/`, React; no llama a `/predict`).
- `03-models/best.pt` es **YOLOv8n de COCO (80 clases)**: no detecta defectos de machete. No hay entrenamiento propio, ni dataset, ni `data.yaml`.
- `detector.py:14-31`: **cualquier caja de cualquier clase** con score ≥ 0.25 ⇒ DEFECTO (hay que filtrar por clases de defecto).
- Problemas: `.gitignore` raíz es un JPEG; `API_PASS` sin generar; `.env.example` borrado; `main(1).py` y `tests/test_api.py` obsoletos; sin CI (`.github/` no existe); Dockerfile en `python:3.12` aunque `pyproject` pide ≥3.13; dependencias sin fijar; `pyproject` sin pillow/multipart/ultralytics; no se aplica orientación EXIF; `inference_ms` excluye la carga perezosa del modelo; `/health` da 200 sin modelo; `/docs` y `/` abiertos; scripts imprimen el token; `01-ui/backend/app/config.py` trae secretos por defecto.

---

## 3. Decisiones fijas (no requieren replantearse)

Cada una se justifica con las lecturas del curso. Referencias completas en la sección 11.

| ID | Decisión | Justificación |
|---|---|---|
| **D1** | **La unidad de partición es el machete físico**, nunca la foto. Todas las fotos de un machete van al mismo split. | Entrega 2 §VIII. Fotos casi idénticas entre train y test inflan las métricas (fuga). Lectura 7a: el test debe ser independiente del entrenamiento. |
| **D2** | **Alcance por regla (Gate G1):** modo **b** (YOLO, cajas de `falla`) si hay anotaciones suficientes; si no, modo **a** (Pass/Fail). **Modo c se descarta** y se justifica en el reporte. | Entrega 2 §II: elegir (a) con análisis honesto vale más que prometer (c) sin sustento; c exige miles de instancias por clase. |
| **D3** | **Track A (principal si hay cajas):** detector **YOLO11n** (detección, no segmentación) con transfer learning desde COCO. Clase obligatoria: `falla`. `cuchilla` y `Mango` solo si ya están anotadas; si se usan, jamás cuentan como defecto. | El contrato necesita cajas; `-seg` no aporta. Lectura 3: con datos escasos conviene partir de pesos preentrenados; entrenar desde cero con ~100 ejemplos por clase quedó a nivel de azar (Tabla S1). |
| **D4** | **Track B (si no hay cajas suficientes):** detección de anomalías tipo **PatchCore-lite** (backbone ImageNet, banco de parches de piezas OK, kNN) → modo a. Baseline alterno: clasificador MobileNetV3-Small/ResNet18 con capas tempranas congeladas. | CP1 ya propuso PatchCore + MVTec AD (cientos de OK por categoría). No necesita defectos etiquetados con caja. |
| **D5** | **Regla de veredicto:** `DEFECTO` ⇔ existe ≥1 detección de una clase en `DEFECT_CLASSES` (env, por defecto `falla`) con score ≥ τ. `confidence` = score máximo si DEFECTO; `1 − score máximo` si OK. Solo se devuelven en `detections` las clases de defecto. | Arregla el bug de `detector.py` (partes buenas ⇒ DEFECTO). |
| **D6** | **Métricas a nivel pieza (principales):** sensibilidad (recall de defecto), especificidad, **MCC**, **AUC**; reportar matriz de confusión. Accuracy solo informativa. **A nivel caja (modo b):** IoU ≥ 0.5, precisión/recall por clase, mAP@0.5 y mAP@[0.5:0.95]. | Lectura 7a: con clases desbalanceadas, sensibilidad/especificidad dicen más que accuracy; MCC resiste el desbalance; IoU 0.5 y mAP son el estándar de detección. En inspección, un defecto que se escapa (FN) cuesta más que una falsa alarma ⇒ prioridad a recall. |
| **D7** | **Umbral τ** elegido **solo con validación / predicciones fuera de pliegue**, nunca con test. Criterio: minimizar `C_FN·FN + C_FP·FP` con razón por defecto **C_FN:C_FP = 5:1** (supuesto a confirmar con IMACASA); reportar también el τ de Youden. | Lectura 7a: umbral con el test da resultados "irrealmente buenos". Los costos reales vienen de IMACASA (ver ROI, P11). |
| **D8** | **Comparación estadística entre modelos:** en un único test → **McNemar** (sensibilidad y especificidad por separado; binomial exacto si b+c<20) y **DeLong** (AUC; si no hay implementación a mano, usar IC bootstrap por machete). Con validación cruzada repetida agrupada → **Wilcoxon** (2 modelos) o **Friedman** (≥3). **No usar t-test pareado.** Siempre IC 95 % (bootstrap por machete) y admitir cuando el tamaño muestral no permite concluir. | Lectura 7a: el t-test no es válido con remuestreo y subestima la varianza; con pocas piezas los IC serán amplios y hay que decirlo. |
| **D9** | **HPO acotado** (opcional, P5): Optuna, **≤20 trials**, muestreador TPE (o aleatorio), objetivo doble **maximizar MCC (CV agrupada) y minimizar latencia CPU** → frente de Pareto (NSGA-II). Espacio pequeño: `imgsz∈{416,512,640}`, `lr0`, `freeze∈{0,10}`, intensidad de augmentación, `{n,s}`. El test no se toca. | Lectura 1: búsqueda aleatoria > grid cuando pocos hiperparámetros dominan; MOHPO incluye tiempo de inferencia como objetivo. Nielsen: tunear hiperparámetros sobre validación y no sobre test; con 138 imágenes hay riesgo de sobreajustar la validación ⇒ pocos trials. |
| **D10** | **Early stopping** `patience=20` sobre la métrica de validación; test se evalúa **una sola vez** al final. | Nielsen: regla "sin mejora en n épocas". |
| **D11** | **Aumentación solo en train** (rotaciones leves, brillo/contraste moderados, flips si la geometría lo permite). Val/test sin aumentar. No distorsionar color de óxido. | CP1 (protocolo de datos); Lectura 7a. |
| **D12** | **No se usan Transformers ni LoRA en el núcleo.** Se documentan como trabajo futuro: backbone compartido con adaptadores LoRA por estación (PC08/PC10/PC12), que se fusionan sin latencia extra en inferencia. | Lectura 6: la autoatención cuesta O(n²·d) por capa (Tabla 1) y se validó en traducción; Lectura 5: LoRA se validó en modelos de lenguaje y funciona bien con pocos datos (MNLI-100), **no en visión**: se presenta como hipótesis, no como hecho. |
| **D13** | **Reproducibilidad:** semillas fijas, versiones fijadas (`ultralytics`, `torch`), `data/MANIFEST.csv` con sha256 + grupo + split + etiqueta, tarjeta de modelo por versión. | Entrega 2 §VI.2: dado un veredicto, decir con qué versión de datos y modelo se produjo. |
| **D14** | **Auth dual Basic + Bearer**, secretos solo por `.env`. | Discrepancia CP1/Entrega 2. |

---

## 4. Gate G1 — regla de decisión del alcance (se aplica al final de P1)

Entradas (salen de la auditoría): `N_img`, `N_machetes`, estado de etiquetas ∈ {`cajas`, `carpetas`, `ninguna`}, `n_ok_machetes`, `n_def_machetes`, `n_cajas_falla`.

| Situación | Acción |
|---|---|
| Estado `ninguna` | Ir a P2 nivel 1: clasificar cada foto OK/DEFECTO (rápido). Luego reevaluar. |
| Estado `carpetas` y **no** se cumple la condición de cajas | **Modo a, Track B.** Saltar P2 nivel 2. |
| `n_cajas_falla ≥ 40` **y** `n_def_machetes ≥ 12` (heurística del equipo, no de la literatura) | **Modo b, Track A.** |
| Estado `carpetas`, `n_def_machetes ≥ 12` y se puede anotar | P2 nivel 2: dibujar cajas de `falla` (≈1–2 h entre 2 personas) y reaplicar la regla. |
| `n_ok_machetes < 10` o `n_def_machetes < 6` | 🛑 **Detenerse y consultar al usuario**: no hay base para un demo honesto de modelo; se entregaría el servicio con el mejor modelo posible y el análisis de datos insuficientes. |

El resultado se registra en `docs/decisions/001-alcance.md`. Ambos tracks comparten la misma interfaz (`detector.py`, sección 7), de modo que la API no cambia.

---

## 5. Fases

Esfuerzo: S (<1 h), M (1–3 h), L (>3 h). Prioridad: **T1** imprescindible, **T2** importante, **T3** deseable.

### P0 — Higiene del repo y arranque seguro · S · T1
1. `git checkout Camila`; leer `docs/ESTADO.md`.
2. Reemplazar `.gitignore` (hoy es un JPEG: borrar y recrear como texto) con: `data/raw/`, `data/interim/`, `.env`, `runs/`, `mlruns/`, `*.zip`, `__pycache__/`, `.venv/`, `.pytest_cache/`, `logs/`. Crear `.dockerignore`.
3. Eliminar `05-mock-service/app/main(1).py` y `tests/test_api.py` obsoleto. Restaurar `.env.example` (sin valores reales: `MODE`, `MODEL_NAME`, `MODEL_VERSION`, `DEFECT_CLASSES`, `DEFECT_THRESHOLD`, `IMGSZ`, `API_USER`, `API_PASS`, `INFO_TOKEN`).
4. Scripts de arranque: generar `API_PASS` además de `INFO_TOKEN` y **no imprimirlos** (enmascarar). `01-ui/backend/app/config.py`: secretos por variable de entorno.
5. Alinear versión de Python (Dockerfile y `pyproject`) y completar dependencias (pillow, python-multipart, ultralytics fijado, pytest, ruff).
6. Cerrar `/docs`, `/redoc` y `/` (o protegerlos).

**Aceptación:** `git status` limpio de basura; `pytest` ejecuta; ningún secreto en el árbol. **Commit:** `chore: repo hygiene`.

### P1 — Dataset: ingestión, auditoría y manifiesto · M · T1
1. Descomprimir el zip en `data/raw/` (inspección previa con `unzip -l`).
2. Script `tools/audit_dataset.py` (sin abrir imágenes una por una en pantalla) que reporte: nº de imágenes, formatos (convertir HEIC→JPG si aplica), resoluciones, corrupción, **orientación EXIF**, duplicados exactos (sha256) y casi duplicados (hash perceptual), estructura de carpetas/nombres, presencia de anotaciones (YOLO `.txt`, VOC `.xml`, COCO `.json`, carpetas por clase).
3. **Inferir el machete físico:** si los nombres/carpetas traen ID, usarlo; si no, agrupar por similitud (hash perceptual + secuencia de nombres/fecha) y **sobreestimar** grupos (ante duda, juntar). Guardar `grupo` por imagen y pedir al usuario revisar los grupos dudosos.
4. Generar `data/MANIFEST.csv` (ruta relativa, sha256, ancho, alto, grupo, etiqueta, n_cajas) y `docs/dataset_audit.md` (≤40 líneas, con la tabla de Gate G1).
5. Aplicar **Gate G1** y registrar `docs/decisions/001-alcance.md`.

**Aceptación:** manifiesto completo; decisión de alcance escrita. 🛑 **Punto de control:** mostrar al usuario el resumen y la decisión antes de P2/P3. **Commit** (solo manifiesto y docs, sin imágenes).

### P2 — Etiquetado (solo lo que Gate G1 pida) · M–L · T1
- **Guía de anotación** `docs/guia_anotacion.md`: tabla de qué es `falla` en montaje (rellenar con el equipo: mal remachado, desface de cacha, mal ajuste hoja-cacha, óxido en remaches, mal acabado), ejemplos límite y qué NO es falla. Confirmar con el equipo/IMACASA.
- **Nivel 1:** etiqueta OK/DEFECTO por foto (carpetas o CSV).
- **Nivel 2:** cajas de `falla` en formato YOLO (`.txt` normalizado). Herramienta sugerida: Label Studio local o labelImg (no instalar nada sin avisar). `cuchilla` y `Mango` solo si ya existen.
- Revisión cruzada del 20 % de las imágenes por una segunda persona; registrar acuerdo (IoU entre anotadores en la muestra).
- Actualizar `MANIFEST.csv`.

**Aceptación:** cada imagen tiene etiqueta consistente con Gate G1; guía firmada. **Commit:** `docs: annotation guide + manifest labels`.

### P3 — Partición y protocolo de evaluación · M · T1 (usar Opus aquí si hay duda)
1. `tools/make_splits.py`: partición **agrupada y estratificada** por machete y por presencia de defecto (`StratifiedGroupKFold`).
   - **Test final fijo** ≈ 15–20 % de los machetes, congelado, guardado en `data/splits.json` con hash. Se usa **una sola vez**, en P4 al final.
   - Del resto: **CV agrupada de 5 pliegues** (repetida ×3 solo para los 2 finalistas, si el cómputo lo permite) para selección y umbral.
2. **Prueba automática anti-fuga** (`tests/test_splits.py`): ningún grupo aparece en dos splits; hash de `splits.json` coincide con el manifiesto.
3. `tools/evaluate.py` (reutilizable por todos los modelos): entrada = predicciones por imagen (score pieza, cajas); salida = JSON con matriz de confusión, sensibilidad, especificidad, MCC, AUC, métricas de caja (si aplica), **IC 95 % por bootstrap por machete**, y selección de τ en validación según D7 (barrido de umbrales, costo 5:1 y Youden). Funciones de McNemar, Wilcoxon, Friedman y DeLong (o bootstrap) según D8.
4. Documentar en `docs/decisions/002-metricas.md` y `003-particion.md` con la justificación de D1, D6–D8.

**Aceptación:** tests de fuga en verde; `evaluate.py` corre con predicciones sintéticas. **Commit.**

### P4 — Entrenamiento del modelo principal · M–L · T1
1. Medir cómputo (`nvidia-smi`; si no hay GPU, usar Colab con el zip subido a Drive o CPU solo para pruebas cortas). Anotar el tiempo de la 1.ª época para estimar costos.
2. **Track A (YOLO):** `tools/make_yolo_dataset.py` crea `data/interim/yolo/` (symlinks/copias) y `data.yaml` desde `splits.json`. Entrenar `yolo11n.pt` (fallback `yolov8n.pt`): `imgsz=640`, `epochs≤100`, `patience=20`, `seed` fijo, aumentación solo train. Config base: `freeze=10` (capas tempranas, Lectura 3) y variante `freeze=0` con `lr0` bajo. Fijar versión de `ultralytics`.
3. **Track B (anomalías):** implementar PatchCore-lite en `src/anomaly/` (features de capas intermedias de `wide_resnet50_2` o `resnet18`, submuestreo aleatorio del banco ~10 %, kNN, puntaje de pieza = máximo del mapa). Entrenar solo con piezas OK del train; calibrar score→[0,1] (Platt) en validación. Cajas solo si se valida IoU contra anotaciones; si no, modo a.
4. **Baseline obligatorio:** el modelo COCO actual (para mostrar la mejora) y, si hay tiempo, el clasificador ligero.
5. Registrar cada corrida en MLflow local (`mlruns/`, ignorado) o, mínimo, en `runs/registry.csv`: git commit, hash del manifiesto, semilla, versiones, hiperparámetros, métricas.
6. 🛑 **Gate G2:** con métricas de validación reales, decidir (registro `004-modelo.md`):
   - Si recall en validación es utilizable → pasar a P5 (opcional) o directo a P6.
   - Si el modelo no supera al baseline COCO → **entregar igualmente** (el demo honesto es válido), documentar el fallo como caso de falla del reporte, y priorizar P6–P11.

**Aceptación:** `models/<version>/best.pt`, `args.yaml`, `metrics.json`, `model_card.md` (datos, versiones, límites). El test **no se ha tocado** salvo en el paso final de selección única. **Commit** (el `.pt` de ~6 MB va en git normal; pesos mayores a 50 MB no).

### P5 — Optimización acotada y comparación (opcional) · M · T3
Solo si Gate G2 lo aprueba y quedan horas.
1. Optuna (D9), **≤20 trials**, tiempo máximo declarado, semilla fija; guardar el estudio.
2. Elegir de la curva de Pareto la configuración con latencia CPU ≤ **1 s por imagen (supuesto de demo; el ciclo real de la estación se confirma con IMACASA)** y mejor MCC.
3. Comparar finalistas con D8; reportar IC y p-valores **con la advertencia de poca potencia**.
4. Evaluar el **test final una sola vez** con el modelo y τ elegidos; guardar en `docs/resultados_test.md`.

**Aceptación:** `docs/decisions/005-hpo.md` (o 005 = "HPO omitido por tiempo" con justificación). **Commit.**

### P6 — Integración en el servicio · M · T1
1. Refactor de `detector.py` a una interfaz única `Detector.predict(image) -> Result` con backends `yolo` y `anomaly` (var `MODEL_BACKEND`). Implementar D5: filtro `DEFECT_CLASSES`, umbral `DEFECT_THRESHOLD`, `confidence`, y salida solo de clases de defecto.
2. Aplicar orientación EXIF antes de inferir (`ImageOps.exif_transpose`); `image_size` y `bbox` en el sistema de la imagen ya orientada.
3. **Carga del modelo al arrancar** (lifespan) + calentamiento con una imagen de ceros; `inference_ms` mide solo la inferencia; `/health` sigue 200 pero `/info` expone `model_loaded`, `model_version`, `data_hash`, `ultralytics` y `mode`.
4. Validación de entrada: tipo de contenido, tamaño máximo (p. ej. 10 MB), imagen corrupta → 400/422 con JSON claro; sin modelo → 503.
5. Registro de predicciones en `logs/predictions.jsonl` (timestamp, versión, veredicto, confianza, nº cajas, ms; **sin guardar la imagen**) para monitoreo (P9).
6. **Tests** (`pytest`): contrato completo con detector falso; auth (Basic, Bearer, sin credenciales → 401, credencial incorrecta → 401); pieza buena con partes detectadas ⇒ OK; imagen corrupta; y un **test con el modelo real** sobre las imágenes de `tests/samples/` (marcado para omitirse si no hay `best.pt`).
7. `tests/samples/`: 3–5 imágenes reducidas (≤800 px, ≤200 KB): una OK, una o dos con defecto **tomadas del split de test**, y **una donde el modelo falla** (se usará en el reporte).

**Aceptación:** `pytest` en verde; contrato validado campo por campo. **Commit.**

### P7 — Docker, túnel y ensayo de prueba en vivo · M · T1
1. Dockerfile: Python alineado, dependencias fijadas, torch **CPU**, usuario no root, `HEALTHCHECK`, modelo en `/models/best.pt` (montado o copiado; elegir una opción y documentarla). Estimar y reportar el tamaño de la imagen.
2. `docker compose up --build -d`; esperar el healthcheck.
3. Script `scripts/live_test.ps1` (y `.sh`) con las **4 pruebas del profesor**: `/health` → 200; `/info` sin credenciales → 401; `/info` con credenciales → 200 + JSON (probar **Basic y Bearer**); `/predict` con una imagen de `tests/samples/` → 200 + veredicto. Debe imprimir un resumen PASS/FAIL sin mostrar secretos.
4. Túnel: ngrok con dominio fijo (respaldo cloudflared). Correr `live_test` **contra la URL pública**. Verificar que ngrok no inserta pantallas intermedias para `curl`.
5. 🛑 **Gate G3:** ensayo completo desde cero (clonar, `.env` nuevo, build, túnel, 4 pruebas) sin intervención manual. **Rotar** `INFO_TOKEN`/`API_PASS` justo antes de la entrega y escribir las credenciales de prueba solo en la portada del PDF.

**Aceptación:** `live_test` 4/4 PASS por túnel. **Commit.**

### P8 — CI/CD · S–M · T1 (rubrica: 20 pts junto con P9)
1. `.github/workflows/ci.yml`: en cada push/PR → `ruff check`, `pytest` (contrato + fuga de splits), `docker build`, y **smoke test** (levantar el contenedor y llamar `/health`).
2. Segundo job opcional: publicar la imagen en GHCR en tags `v*`.
3. Documentar en `docs/mlops.md` el **despliegue sin tumbar el servicio** (azul/verde con dos contenedores detrás de un proxy y cambio de tráfico tras `/health` en verde; **se documenta, no se implementa**).

**Aceptación:** workflow en verde en GitHub. **Commit.**

### P9 — MLOps mínimo y política de reentrenamiento · M · T1
1. **Versionado:** `data/MANIFEST.csv` con hash; opcional DVC con remoto local/Drive (si no, documentar el plan con DVC). `models/<version>/` con tarjeta de modelo; `/info` devuelve `model_version` y `data_hash`; cada línea de `predictions.jsonl` lleva la versión ⇒ trazabilidad veredicto→modelo→datos.
2. **Política de reentrenamiento** (`docs/politica_reentrenamiento.md`, obligatoria): 
   - *Disparador:* N nuevas imágenes confirmadas por QA (propuesta N=100 o ≥20 defectos nuevos) **o** deriva detectada (cambio de la distribución de confianza, prueba KS contra la ventana de referencia) **o** revisión trimestral.
   - *Datos:* QA confirma el veredicto (humano en el bucle); las piezas nuevas entran por machete a train/val/test respetando D1; el test congelado no cambia salvo versión mayor.
   - *Compuerta champion/challenger:* el nuevo modelo reemplaza al de producción solo si supera al champion en el **test fijo** (sensibilidad ≥ la actual sin que la especificidad baje más de un margen acordado, y comparación D8). Incluir **rollback** (la versión anterior sigue en `models/` y se reactiva cambiando `MODEL_VERSION`).
   - *Monitoreo:* confianza por pieza, tasa de defecto, % de piezas de baja confianza enviadas a revisión manual, latencia p50/p95, alarma si la tasa de defecto o la confianza media se salen de la banda esperada.
3. Script `tools/drift_check.py` que lee `predictions.jsonl` y compara con la referencia (demo funcional mínimo).

**Aceptación:** documento completo y script ejecutable. **Commit.**

### P10 — Interfaz y demo comercial · M · T2
1. **Mínima (obligatoria):** página estática servida por la API (`/ui`): formulario de credenciales, subir imagen, mostrar veredicto, confianza, JSON y la imagen con cajas dibujadas (canvas). Debe verse bien proyectada y no mostrar secretos.
2. **Vitrina (si hay tiempo):** conectar el tablero `01-ui/` (3 estaciones del CP1) para que PC10 llame al `/predict` real; PC08/PC12 quedan simuladas y rotuladas como tales.
3. Preparar el **guion de demo de 5 minutos**: caso OK, caso defecto con cajas, caso de falla honesta, historial, y cómo se integraría PC08/PC12.

**Aceptación:** demo completa sin tocar código en vivo. **Commit.**

### P11 — Reporte PDF (≤25 pp) y propuesta a IMACASA · L · T1
Estructura mapeada a la rúbrica (la redacción final puede hacerla el usuario con apoyo de Claude; Claude Code solo prepara tablas, figuras y resultados reales):

| Sección | Contenido | Pts |
|---|---|---|
| 1 Resumen ejecutivo y propuesta de valor | problema, solución, beneficios, ROI | – |
| 2 Alcance del detector (a/b/c) | decisión de Gate G1 con evidencia | 15 |
| 3 Pipeline y demo | preproceso → modelo → postproceso → respuesta; ejemplos reales: OK, DEFECTO con cajas y **un fallo explicado** | 15 |
| 4 Datos y estimación para producción | tabla por defecto (OK, con defecto, split 70/15/15, argumento), **convertida a machetes físicos**; contraste con lo que realmente se tuvo (138 fotos / N machetes) | 10 |
| 5 Métricas y rigor | D6–D8 justificadas con la literatura; resultados con IC y advertencias | (en 3) |
| 6 Arquitectura e integración PC08/PC10/PC12 | flujo cámara→captura→inferencia→BD→UI; contrato común; perfil por estación | 5 |
| 7 Esquema de planta | bosquejo propio: quién opera, dónde, dispositivo, captura, veredicto, conexión (reusar la cabina/pórtico del CP1) | 10 |
| 8 MLOps | CI/CD, versionado, política de reentrenamiento (P8–P9) | 20 |
| 9 Plan a 6 meses | fases mes a mes, hardware con rangos, necesidades de IMACASA, riesgos y mitigaciones, demo→piloto→producción | 15 |
| 10 Trabajo futuro | LoRA/Transformers por estación (D12), más defectos, modo c | – |
| Anexos y referencias (IEEE) | referencias de la sección 11 | 5 |

**ROI sin inventar cifras:** incluir un modelo con **variables pendientes de IMACASA** (unidades/día, tasa de defectos, costo de un defecto que llega al cliente, costo de retrabajo/falsa alarma, nº y costo de inspectores) y la fórmula de ahorro; presentar escenarios (conservador/base/optimista) marcados como supuestos. La razón C_FN:C_FP de D7 se actualiza con esos datos.

Lista de lo que se le pide a IMACASA: acceso a la línea y a piezas OK/defectuosas por lote, tolerancias y definición de cada defecto, tiempo de ciclo de la estación, costos anteriores, y un responsable de QA para confirmar etiquetas.

**Aceptación:** PDF ≤25 pp; todas las cifras del reporte trazables a `docs/` o a `metrics.json`.

### P12 — Cierre · S · T1
- Checklist final de la sección 10 completo; `README.md` con instrucciones de reproducción (clonar → `.env` → build → túnel → `live_test`).
- Congelar: tag `v1.0-entrega`, `git status` limpio, repo sin datos ni secretos.
- Ensayo final de Gate G3 el mismo día de la presentación; túnel activo antes de la clase.

---

## 6. Orden de ejecución y recorte si falta tiempo (≈1 día)

1. **Ruta crítica:** P0 → P1 → (P2) → P3 → P4 → P6 → P7. Con esto el servicio y el demo funcionan.
2. **Luego:** P8 → P9 → P10(mínima) → P11 → P12.
3. **Recortes en este orden si falta tiempo:** P5 (HPO) → P10 vitrina 3 estaciones → repetición ×3 de la CV → DVC (queda solo el manifiesto).
4. **Nunca recortar:** protocolo anti-fuga (D1), umbral solo con validación (D7), caso de falla honesta, 4 pruebas en vivo por túnel, política de reentrenamiento.

**Contingencias**
- *Entrenamiento no converge o no supera al baseline:* entregar igual, reportar con honestidad (Entrega 2 §IV) y usar ese caso como "falla explicada".
- *Sin GPU:* Colab para P4; el resto corre en CPU.
- *El zip trae anotaciones en otro formato:* convertir a YOLO en `make_yolo_dataset.py` y registrar la conversión.
- *Fotos con orientación inconsistente:* normalizar con EXIF en la ingestión y en el servicio (P1 y P6).
- *Ngrok falla:* cloudflared de respaldo y avisar al profesor de la URL nueva.

---

## 7. Interfaz de `detector.py` (para que los dos tracks sean intercambiables)

```
class Result: verdict, confidence, detections[list of (bbox_xywh, score, label)], inference_ms
class Detector:
    load()                      # carga única al arrancar + calentamiento
    predict(pil_image) -> Result  # aplica D5; solo clases de defecto en detections
env: MODEL_BACKEND=yolo|anomaly, MODEL_NAME, MODEL_VERSION, MODE=a|b,
     DEFECT_CLASSES=falla, DEFECT_THRESHOLD=<τ de validación>, IMGSZ=<el del entrenamiento>
```
En modo a, `detections` se omite del JSON aunque el backend internamente tenga cajas.

---

## 8. Mapa lecturas → decisiones (para el reporte)

| Lectura | Qué aporta al proyecto | Decisiones |
|---|---|---|
| L1 Hyperparameter optimization (Tan et al., 2024) | Búsqueda aleatoria vs grid; Hyperband/ASHA; HPO multiobjetivo con tiempo de inferencia; herramientas (Optuna) | D9 |
| L2 Nielsen, Neural Networks and Deep Learning | Validación vs test, sobreajuste, early stopping, entropía cruzada | D7, D9, D10 |
| L3 Yosinski et al., How transferable are features… | Capas tempranas generales; congelar vs afinar; entrenar desde cero con pocos datos falla; co-adaptación frágil en capas medias | D3, D4, hiperparámetro `freeze` |
| L5 Hu et al., LoRA | Adaptación eficiente con pocos parámetros, sin latencia al fusionar; evidencia en lenguaje | D12 (trabajo futuro) |
| L6 Vaswani et al., Attention Is All You Need | Costo O(n²·d) de la autoatención; arquitectura Transformer | D12 |
| L7a Rainio et al., Evaluation metrics and statistical tests | Matriz de confusión, sensibilidad/especificidad/MCC/AUC, IoU/mAP, elección del umbral, McNemar/DeLong/Wilcoxon/Friedman, problemas del t-test y del remuestreo | D6, D7, D8 |

---

## 9. Plantilla de registro de decisión (`docs/decisions/NNN-titulo.md`)

```
# NNN — Título
Fecha: AAAA-MM-DD · Fase: Pn · Estado: aceptada | reemplazada
Decisión: (una frase)
Contexto y datos que la motivan: (números reales del proyecto)
Alternativas consideradas: (y por qué no)
Justificación: (lectura/estudio + evidencia propia)
Riesgos y límites: (qué no garantiza esta decisión)
Cómo se verifica: (test, métrica, archivo)
```

---

## 10. Checklist de progreso (Claude Code lo marca al cerrar cada fase)

- [x] P0 higiene del repo y secretos
- [x] P1 dataset auditado, manifiesto, Gate G1 → `001-alcance.md`
- [ ] P2 etiquetas y guía de anotación (según Gate G1)
- [x] P3 splits agrupados, tests anti-fuga, `evaluate.py`, `002`/`003` (según Adenda A)
- [x] P4 modelo entrenado, tarjeta de modelo, Gate G2 → `004-modelo.md`
- [x] P5 HPO y comparación (o `005` de omisión justificada)
- [ ] P6 servicio integrado, tests de contrato, muestras
- [ ] P7 Docker + túnel + `live_test` 4/4 (Gate G3)
- [ ] P8 CI en verde
- [ ] P9 versionado + política de reentrenamiento + `drift_check`
- [ ] P10 interfaz y guion de demo
- [ ] P11 reporte PDF y propuesta a IMACASA
- [ ] P12 cierre, tag, ensayo final

---

## 11. Referencias (IEEE, para el reporte)

[1] J. M. Tan, H. Liao, W. Liu, C. Fan, J. Huang, Z. Liu y J. Yan, "Hyperparameter optimization: Classics, acceleration, online, multi-objective, and tools," *Math. Biosci. Eng.*, vol. 21, no. 6, pp. 6289–6335, 2024.
[2] M. Nielsen, *Neural Networks and Deep Learning*, caps. 1–3 (en línea).
[3] J. Yosinski, J. Clune, Y. Bengio y H. Lipson, "How transferable are features in deep neural networks?," en *Proc. NIPS*, 2014.
[4] E. J. Hu et al., "LoRA: Low-rank adaptation of large language models," arXiv:2106.09685, 2021.
[5] A. Vaswani et al., "Attention is all you need," en *Proc. NIPS*, 2017.
[6] O. Rainio, J. Teuho y R. Klén, "Evaluation metrics and statistical tests for machine learning," *Sci. Rep.*, vol. 14, art. 6086, 2024.
[7] K. Roth et al., "Towards total recall in industrial anomaly detection," en *Proc. CVPR*, 2022. (citada en el CP1)
[8] P. Bergmann et al., "MVTec AD: A comprehensive real-world dataset for unsupervised anomaly detection," en *Proc. CVPR*, 2019. (citada en el CP1)
[9] Ultralytics, "YOLO11," documentación y ficha de modelo. (citada en el CP1)

> Nota: las referencias [7]–[9] vienen del CP1; verificar títulos, páginas y URLs contra el PDF del CP1 antes de entregar.

---

## Adenda A: protocolo reducido

Fecha: 2026-12-02. Decisión del equipo sobre el Gate G1: no hay más fotos; se sigue en modo b / Track A. Donde difiera, esta adenda reemplaza a D6, D7, D8 y a las fases P3-P5.

1. **Grupos:** se fusionan M07+M08 y M03+M04 (ante la duda, juntar); M02 y M05 quedan como un grupo cada uno; la foto 0 de M06 se queda en M06. Las fotos grupales (índices 121 y 123-133) quedan fuera de train/val/test y se guardan en `data/interim/grupales/` solo para demo cualitativa. El manifiesto conserva `grupo` y añade `grupo_final`.
2. **Partición:** sin test congelado (6 grupos). GroupKFold k=3 (2 grupos por pliegue, equilibrando cajas de `Falla`), predicciones fuera de pliegue para todas las imágenes no grupales, y modelo final entrenado con todos los grupos, declarado **SIN validación independiente**. La prueba anti-fuga se mantiene.
3. **Métricas:** a nivel caja, precisión, recall, mAP@0.5 y mAP@[0.5:0.95] por clase, con IoU ≥ 0.5 (mAP@[0.5:0.95] recorre umbrales de 0.5 a 0.95). A nivel pieza, solo sensibilidad (se detecta al menos 1 `Falla` por machete). **Limitación:** no se calculan especificidad, MCC ni AUC por pieza porque no hay piezas OK. Proxy: tasa de falsas alarmas por vista en imágenes no grupales sin cajas de `Falla`, rotulada "proxy, no equivale a piezas OK".
4. **Incertidumbre:** IC 95 % por bootstrap por grupo; serán amplios. McNemar y DeLong no aplican; baseline COCO vs YOLO11n se compara de forma descriptiva más bootstrap.
5. **Umbral τ:** sobre predicciones fuera de pliegue, máximo F2 a nivel caja (más peso al recall). Es optimista porque no hay test independiente.
6. **Clases:** se entrenan las 3 (`classes.txt`: 0 `Cuchilla`, 1 `Falla`, 2 `Mango`); solo `Falla` cuenta como defecto (D5). El servicio debe usar `DEFECT_CLASSES=Falla`, con mayúscula, o comparar sin distinguir mayúsculas.

---

## Adenda B: ajustes tras revisar la Entrega 2

Fecha: 2026-12-02. Donde difiera, esta adenda reemplaza a las fases P6, P7, P9 y P11 y a lo anterior del plan.

1. **P9, champion/challenger:** hoy no hay test independiente (Adenda A). El "conjunto de prueba fijo" será el **primer lote de machetes nuevos de IMACASA**, con piezas OK y con defecto etiquetadas por QA, congelado y versionado por hash. Mientras no exista, la compuerta usa la validación cruzada agrupada y **se declara no independiente**.
2. **P7, credenciales y túnel:** el profesor corre pruebas automatizadas y necesita la URL del túnel antes de la presentación. El dominio ngrok y las credenciales finales se fijan **al menos 1 día antes**, se le envían y **no se rotan después**. Sustituye la instrucción de P7.5 de rotar justo antes de la entrega.
3. **P6 y P11, demo y muestras:** no hay piezas OK. El caso OK de la demo es una vista sin `Falla` detectada y se rotula **"vista sin Falla detectada, no pieza certificada buena"** (vale también para P10). `tests/samples/` es **entregable**, porque el profesor prueba con imágenes del repo. El `README.md` debe traer los **4 comandos `curl` de la Entrega 2**.
4. **P11, sección 9 del reporte:** además de lo previsto, incluir:
   - la decisión explícita **edge o cloud**, con los requisitos de cómputo en el borde (si es edge) o la ubicación en la nube (si es cloud);
   - las herramientas MLOps;
   - los siguientes pasos para refinar el modelo de visión.
5. **P11, sección 4 del reporte:** la tabla de datos lleva **una fila por tipo de defecto dentro de `Falla`**, con la cantidad convertida a **machetes físicos** y la curva de aprendizaje (`curva_aprendizaje.md`) como evidencia. Los tipos dependen de la respuesta del anotador (`guia_anotacion.md`, pregunta 1), aún pendiente. La curva no permite extrapolar cuántos machetes harían falta: las cantidades se presentan como estimación con sus supuestos, no como resultado de la curva.
