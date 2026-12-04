# Inspección visual de defectos asistida por IA · PC10 Montaje · IMACASA

**Ingeniería de la IA · Entrega 2 · Plan de desarrollo**

| | |
|---|---|
| Equipo | PC10, Montaje, Grupo 6 |
| Integrantes | Enrique Adonay, Camila Jovel, Lucy Guerra, Oliver Rivera |
| Repositorio | https://github.com/Orlen-07/PBL_IA |
| URL del túnel | https://slush-poise-commotion.ngrok-free.dev/ |
| Credenciales (Basic) | ⟨completar SOLO en el PDF; no subir a GitHub⟩ |
| Reporte completo | PDF de la Entrega 2 (plan de implementación, 6 meses) |

## Resumen

Demo funcional que recibe la foto de un machete, responde **OK** o **DEFECTO** y encierra las regiones defectuosas. Incluye una API en Docker, interfaces web, integración continua y una demostración de despliegue canario sobre una flota simulada. El modelo ilustra el flujo: **no está validado para decidir solo en producción**.

**Qué se propone a IMACASA:** pasar en 24 semanas del demo a una estación de inspección asistida por IA en Montaje (PC10), con un camino definido hacia Enderezado (PC08) e Inyectado (PC12). El sistema no rechaza piezas por sí solo hasta que la gerencia lo acepte en el mes 6.

| Decisión | Qué se propone |
|---|---|
| Alcance del detector | Modo (b): veredicto y cajas, sin clasificar el tipo |
| Modo de operación | Cabina fija junto a Montaje, con pedal y pantalla |
| Cómputo | Computadora edge en la estación: sin internet, las fotos no salen de planta |
| Duración y costo | 6 meses y US$ 7 560 a 12 510 para el piloto (sin licencia de software); cada estación adicional US$ 3 790 a 7 200 |
| Meta del modelo | Detectar al menos 9 de cada 10 defectos con 2 o menos falsas alarmas por cada 10 piezas buenas, medido en una prueba fija acordada con Calidad |
| Mantenimiento | Versionado de datos y modelos, reentrenamiento con disparadores, compuerta champion/challenger y vuelta atrás |

## Contenido

1. [Alcance del detector](#1-alcance-del-detector-modo-b-detección-y-localización)
2. [Servicio de inferencia en Docker](#2-servicio-de-inferencia-en-docker)
3. [Demo del modelo de visión](#3-demo-del-modelo-de-visión)
4. [Demostración en interfaz](#4-demostración-en-interfaz)
5. [Implementación en planta](#5-implementación-en-planta)
6. [Arquitectura e integración de las 3 estaciones](#6-arquitectura-e-integración-de-las-3-estaciones)
7. [Prácticas de MLOps](#7-prácticas-de-mlops)
8. [Plan de desarrollo a 6 meses](#8-plan-de-desarrollo-a-6-meses)
9. [Datos necesarios para producción](#9-datos-necesarios-para-producción)
10. [Estructura del repositorio](#10-estructura-del-repositorio)
11. [Referencias](#referencias)

# 1. Alcance del detector: modo (b), detección y localización

El sistema responde OK o DEFECTO y marca cada región defectuosa, sin decir de qué defecto se trata.

**Justificación.** Las etiquetas actuales tienen una sola clase de defecto, `Falla`; las otras dos (`Cuchilla`, `Mango`) son partes de la pieza. Con 134 fotos de 8 machetes defectuosos y ningún machete bueno no hay ejemplos suficientes por tipo para clasificar (modo c). Localizar ayuda a QA a revisar el punto señalado, y el tipo de defecto se registrará como dato para pasar al modo (c) cuando haya fotos. Pasar al modo (c) exige reetiquetar por tipo de defecto y reunir suficientes ejemplos de cada uno.

**Datos del demo:** 134 fotos, 92 con falla y 225 cajas de falla, sin iluminación controlada.

## 1.1 Viabilidad por punto de inspección (propuesta)

| Punto de PC10 | Enfoque propuesto |
|---|---|
| Mal acabado | Visión 2D con luz difusa |
| Mal remachado | Visión 2D de alta resolución |
| Remaches con óxido | Visión 2D sobre recorte |
| Mal ajuste | Captura especial: vista cercana y luz lateral |
| Desface de cacha | Medición geométrica calibrada (compartido con PC12) |
| Largo fuera de tolerancia | Medición con cámara calibrada y escala |
| Ancho fuera de tolerancia | Medición con cámara calibrada y escala |
| Espesor | Instrumento (calibrador o micrómetro) |

Largo, ancho, desface y espesor quedan **fuera del demo**. Un OK significa "no se vio una falla como las del entrenamiento", no "pieza conforme".

# 2. Servicio de inferencia en Docker

## 2.1 Endpoints

| Endpoint | Autenticación | Función |
|---|---|---|
| `GET /health` | No | `{"status":"ok"}` |
| `GET /info` | Sí | Equipo, estación, modo, modelo, versión, versión de datos, timestamp |
| `POST /predict` (campo `file`) | Sí | Veredicto, confianza, cajas, tamaño y tiempo |
| `POST /feedback` | Sí | QA confirma o corrige un veredicto |
| `GET /stats`, `GET /history` | Sí | Indicadores e historial |

Autenticación Basic o Bearer. El servicio se publica con un túnel (ngrok; cloudflared de respaldo).

**Contrato de `POST /predict`** (multipart/form-data, campo `file`). En modo b no hay campo `label`:

```json
{
  "verdict": "OK" | "DEFECTO",
  "confidence": 0.0-1.0,
  "mode": "b",
  "detections": [ { "bbox": [x, y, w, h], "score": 0.0-1.0 } ],
  "image_size": [w, h],
  "inference_ms": 34.6
}
```

`bbox` está en píxeles: esquina superior izquierda, ancho y alto.

## 2.2 Cómo ejecutarlo

```bash
git clone https://github.com/Orlen-07/PBL_IA.git
cd PBL_IA/05-mock-service
cp .env.example .env            # cambiar las claves
docker compose up --build -d    # interfaz en http://127.0.0.1:8000
./run-tunnel.sh                 # URL pública
```

Interfaz de planta (opcional), desde la raíz y con el servicio ya levantado: `bash 01-ui/run.sh` → http://127.0.0.1:8100

## 2.3 Prueba del contrato

```bash
curl -i https://<url>/health                                   # 200
curl -i https://<url>/info                                     # 401
curl -i -u <cred> https://<url>/info                           # 200
curl -i -u <cred> -F "file=@examples/defecto_1.jpeg" https://<url>/predict
```

**Captura 1:** `/health` (200) e `/info` sin credenciales (401), por la URL pública.

![Captura 1: /health 200 e /info 401](report/figures/captura_01_health_info401.png)

**Capturas 2 y 3:** `/info` con credenciales (200, clave oculta) y `/predict` con su respuesta JSON.

![Capturas 2 y 3: /info con credenciales y /predict](report/figures/captura_02_03_info_predict.png)

# 3. Demo del modelo de visión

## 3.1 Pipeline

1. **Entrada:** validación del archivo (máximo 10 MB), orientación EXIF y conversión a RGB.
2. **Preproceso:** escalado con relleno a 960 px.
3. **Modelo:** YOLOv8n ajustado, 100 épocas [1], con tres clases (`Falla`, `Cuchilla`, `Mango`). Solo `Falla` cuenta como defecto.
4. **Postproceso:** supresión de no máximos, solo cajas `Falla`, umbral 0.25 y solo las que caen (al menos 50 %) sobre una `Cuchilla` o un `Mango` detectado; si no se detecta ninguna parte, se conservan todas.
5. **Respuesta:** DEFECTO si queda al menos una caja. `confidence` es el mayor puntaje; si es OK, 1 menos el mayor puntaje bajo el umbral. No es una probabilidad calibrada. La interfaz marca para revisión manual las piezas con puntaje entre 0.10 y 0.50.

## 3.2 Comparación YOLOv8n y YOLO11n

Promedio de 3 semillas, partición 70/30; matriz de confusión sumada (134 predicciones), umbral 0.25.

| Métrica | YOLOv8n | YOLO11n |
|---|---|---|
| AUROC por imagen | 0.909 ± 0.037 | 0.913 ± 0.049 |
| Recall | **0.86** | 0.73 |
| Falsas alarmas sobre piezas sin falla | 0.21 | **0.09** |
| TP / FP / FN / TN | 79 / 9 / 13 / 33 | 67 / 4 / 25 / 38 |
| mAP50 de `Falla` | 0.465 ± 0.197 | 0.458 ± 0.148 |

![Comparación de modelos](report/figures/comparacion.png)

**Decisión: YOLOv8n.** AUROC y mAP50 son equivalentes dentro de la variación. Con el umbral fijado, YOLOv8n deja escapar menos defectos (13 contra 25), y en calidad un defecto que pasa cuesta más que una revisión extra. Parte de la diferencia es el punto de operación: YOLO11n con umbral 0.10 alcanza recall 0.87 y falsas alarmas 0.26.

Otros experimentos con YOLO11n (v0.2), evaluados con particiones por grupo, se conservan como evidencia en [`experimentos/camila/`](experimentos/camila/). No son comparables directamente con la tabla anterior: con la partición oficial dieron mAP@0.5 de 0.207 y recall de 0.402 (en entrenamiento el recall es 1.0, señal de sobreajuste); con la partición alternativa, mAP@0.5 de 0.149 y recall de 0.361.

**Qué no se puede afirmar todavía (limitaciones):**

1. El conjunto no contiene machetes buenos, solo vistas sin `Falla`: no se mide la tasa real de falsas alarmas ni existe accuracy.
2. Las cifras de esta tabla y las de los experimentos propios usaron particiones y umbrales distintos.
3. La partición fue por foto y no por machete, así que las cifras pueden ser optimistas; no hay conjunto de prueba independiente; las métricas no se midieron sobre el peso final desplegado y se obtuvieron antes del filtro de partes del postproceso; la localización es débil.
4. Con un umbral que favorece detectar defectos, el modelo propio marcó falla en cerca del 71 % de las vistas sin `Falla` de un proxy de 14 vistas.
5. La clase `Falla` agrupa defectos distintos (remaches y óxido, agujero de remache faltante, costura del mango, ranuras de la hoja), lo que vuelve ambiguo el criterio.

## 3.3 Ejemplos reales del servicio

### Caso con defecto

![Defecto detectado](report/figures/defecto_1_cajas.jpg)

```json
{"verdict":"DEFECTO","confidence":0.7768,"mode":"b",
 "detections":[{"bbox":[359,475,80,101],"score":0.7768},
               {"bbox":[325,688,95,105],"score":0.762}],
 "image_size":[900,1600],"inference_ms":172.9}
```

Marca las dos perforaciones dañadas de la cacha de madera.

### Caso OK

![Pieza sin falla detectada](report/figures/ok_1_cajas.jpg)

```json
{"verdict":"OK","confidence":1.0,"mode":"b","detections":[],
 "image_size":[1200,1600],"inference_ms":200.1}
```

### Caso donde el demo falla

![Falsas alarmas en el fondo](report/figures/falla_1_cajas.jpg)

```json
{"verdict":"DEFECTO","confidence":0.7152,"mode":"b",
 "detections":[{"bbox":[466,166,45,40],"score":0.7152},
               {"bbox":[366,798,29,27],"score":0.4728},
               {"bbox":[317,203,32,29],"score":0.4296},
               {"bbox":[495,1372,58,57],"score":0.4249},
               {"bbox":[426,639,40,35],"score":0.3003}],
 "image_size":[1200,1600],"inference_ms":253.9}
```

Cuatro de las cinco cajas están sobre **agujeros del estante**, no sobre el machete. **Causas probables:** los agujeros oscuros se parecen a una perforación o cavidad, el fondo no está controlado, hay pocas fotos y el sistema no exige que la falla esté dentro de la pieza. **Mejoras:** el postproceso ya descarta las cajas `Falla` que no caen sobre una `Cuchilla` o un `Mango` (este ejemplo se generó antes del filtro y su efecto se mide con `scripts/eval_part_filter.py`). Quedan por hacer: fondo mate uniforme e imágenes de fondo sin falla al entrenar.

# 4. Demostración en interfaz

## 4.1 Inspección (puerto 8000)

**Captura 4:** pantalla de acceso.

![Captura 4: acceso](report/figures/captura_04_acceso.png)

**Captura 5:** "Inspeccionar" con una pieza y sus cajas.

![Captura 5a: Inspeccionar, veredicto](report/figures/captura_05a_inspeccionar.png)

![Captura 5b: pieza con sus cajas](report/figures/captura_05b_pieza_con_cajas.png)

**Captura 6:** "Historial", con confirmación de QA y exportación a CSV.

![Captura 6: historial](report/figures/captura_06_historial.png)

**Captura 7:** "Indicadores".

![Captura 7: indicadores](report/figures/captura_07_indicadores.png)

**Captura 8:** "Modelo" (ficha del modelo: versión, versión de datos, umbral).

![Captura 8: modelo](report/figures/captura_08_modelo.png)

## 4.2 Interfaz de planta (puerto 8100)

PC10 usa el modelo real; PC08 y PC12 son simulados.

**Captura 9:** tablero de las tres estaciones, vista de Montaje (PC10) con el modelo real e historial de planta.

![Captura 9a: tablero de las tres estaciones](report/figures/captura_09a_tablero_planta.png)

![Captura 9b: Montaje (PC10)](report/figures/captura_09b_montaje_pc10.png)

![Captura 9c: historial de planta](report/figures/captura_09c_historial_planta.png)

# 5. Implementación en planta

**Enfoque:** cabina fija fuera de línea en PC10. Para la primera fase se descarta la estación sobre banda (obliga a sincronizar el disparo y controlar vibración) y la app móvil (no controla luz ni distancia).

![Bosquejo de la estación de Montaje](report/figures/bosquejo_estacion.png)

```mermaid
flowchart TB
  QA[Operario de QA] -->|1. coloca la pieza| CUNA
  subgraph CABINA[Cabina opaca]
    CAM[Cámara cenital] --- LUZ[Luz difusa y rasante]
    CUNA[Cuna con topes y regla de escala]
  end
  BTN[Botón o pedal] -->|2. dispara| CAM
  CAM -->|3. imagen por cable| EDGE[Mini PC con Docker /predict]
  EDGE -->|4. veredicto y cajas| MON[Monitor OK o DEFECTO]
  MON -->|5. QA confirma o corrige| QA
  EDGE --> SRV[(Historial)]
```

| Aspecto | Propuesta |
|---|---|
| Quién opera | Un inspector de Calidad por turno, entrenado en 2 horas |
| Dónde | Puesto fijo junto a PC10, fuera de la línea (ubicación a acordar con IMACASA) |
| Captura | Cara A, voltear, cara B y una vista de canto/unión para la cacha; el pedal dispara con luz y exposición fijas y una regla de escala visible en cada foto |
| Veredicto | Texto grande y color (verde OK, rojo DEFECTO), legible a 2 m, con porcentaje de confianza y recuadro rojo sobre cada falla; DEFECTO si lo es cualquier vista |
| Conexión | Cámara por cable al mini PC, que ejecuta el servicio; la aplicación lo consulta por la red local |
| Ergonomía | Cuna a la altura del codo, una sola posición posible; pedal para tener las manos libres; sin pantalla táctil |
| Contingencia | Si el servicio no responde, QA inspecciona a mano como hoy y lo registra; una UPS permite apagar el equipo sin dañar los registros |

**Procedimiento:** (1) escanear o digitar el ID de la pieza; (2) colocarla en la cuna y pisar el pedal; (3) leer el veredicto (si es DEFECTO, se aparta); (4) si el puntaje está entre 0.10 y 0.50 aparece "Revisión manual recomendada"; (5) confirmar o corregir con un botón.

# 6. Arquitectura e integración de las 3 estaciones

```mermaid
flowchart LR
  subgraph PC08[PC08 Enderezado]
    C1[Cámara] --> E1[Nodo edge /predict]
  end
  subgraph PC10[PC10 Montaje]
    C2[Cámara] --> E2[Nodo edge /predict]
  end
  subgraph PC12[PC12 Inyectado]
    C3[Cámara] --> E3[Nodo edge /predict]
  end
  E1 & E2 & E3 --> S[(Servidor de planta: resultados, imágenes, registro)]
  S --> UI[Tablero e historial]
  UI --> QA[QA confirma o corrige]
  QA --> S
  S --> T[Reentrenamiento y compuerta]
  T --> E1 & E2 & E3
```

Las tres estaciones comparten el contrato `/predict`, la aplicación, el registro de piezas y las prácticas de MLOps, y cambian el modelo, el catálogo de defectos, el protocolo de captura y la cabina. El desface de cacha usa lógica común en PC10 y PC12.

| Componente | Estado |
|---|---|
| Servicio de inferencia PC10 | Implementado |
| Interfaz de planta conectada a PC10 | Implementado |
| PC08 y PC12 | Simulados |
| Flota y despliegue canario | Demostración con 10 máquinas simuladas |
| Servidor central con PostgreSQL y almacenamiento de imágenes | Propuesto |

# 7. Prácticas de MLOps

## 7.1 CI/CD

El flujo [`.github/workflows/ci.yml`](.github/workflows/ci.yml) corre en cada push: linter del servicio (ruff), pruebas del contrato, postproceso, ONNX, agente y reglas de flota; construye la imagen, prueba `/predict` con el modelo real, prueba el backend y compila la interfaz.

**Captura 10:** ejecución del CI en verde en GitHub Actions.

![Captura 10: CI en verde](report/figures/captura_10_ci_verde.png)

**Despliegue sin caída (propuesto, azul-verde):** (1) se levanta el contenedor nuevo en otro puerto con el modelo nuevo; (2) se espera `/health` 200 y se ejecuta `smoke_test.py`; (3) un proxy inverso cambia el tráfico; (4) el contenedor anterior se conserva 24 horas para volver atrás. El demo usa un solo contenedor, así que reiniciarlo interrumpe unos segundos.

## 7.2 Versionado y reproducibilidad

- `03-models/registry.json` guarda versión, SHA-256 del peso, versión de datos y parámetros.
- Cada predicción queda en `predictions.jsonl` con `request_id`, hash de la imagen, versión de modelo y de datos.
- La versión de datos es un hash del contenido (fotos, etiquetas y `classes.txt`), calculado con `scripts/data_version.py`.
- El endpoint `/info` informa la versión de modelo activa y la versión de datos.
- Los modelos pueden exportarse a ONNX [7] con un archivo de configuración (clases, resolución, umbrales y versión). Los paquetes de la demo no se versionan en Git.
- **Pendiente:** DVC para datos [2] y registro de modelos de MLflow [3]; el umbral τ calibrado se versiona con el modelo.
- **Cadena de reproducibilidad:** dado un veredicto se sigue versión del modelo → ejecución en MLflow → commit de código y versión de datos en DVC.

## 7.3 Política de reentrenamiento

![Ciclo de reentrenamiento con compuerta](report/figures/ciclo_reentrenamiento.png)

**Disparador (lo primero que ocurra):**

| Disparador | Condición |
|---|---|
| Desacuerdo con el inspector | Más de 1 de cada 10 piezas (10 %) en una semana |
| Cambio en la línea | Cambio de producto, referencia, cacha, proveedor, luz o cámara: reentreno con una captura de unos 30 machetes del cambio |
| Datos nuevos | 200 piezas nuevas confirmadas |
| Deriva detectada | PSI de la distribución de confianza mayor que 0.2 frente a la semana de referencia (`scripts/drift.py`), o tasa de defectos fuera de ±3σ |
| Calendario | Revisión trimestral |

**Datos:** QA confirma el veredicto (`/feedback`, humano en el bucle) y un etiquetador corrige las cajas de los errores. Cada pieza nueva se asigna a una partición por su identificador: todas las fotos de un machete van a un solo grupo. Un 10 % de las confirmaciones lo revisa un segundo inspector. El conjunto de prueba se congela y no se usa para entrenar ni para elegir el umbral.

**Compuerta champion/challenger (propuesta para producción, `scripts/gate.py`):** mismo conjunto de prueba; recall ≥ 0.90 y no menor que el del modelo actual; falsas alarmas ≤ máximo(0.20, actual); mAP50 no baja más de 0.02. El modelo actual **no alcanza** el recall 0.90 en la evaluación de la sección 3.2.

Criterios adicionales propuestos, aún no implementados en `gate.py`: (1) no ser peor que el champion según una prueba pareada de McNemar; (2) no bajar más de 5 puntos el recall de ningún tipo de defecto; (3) latencia p95 ≤ 1 s y pasar las pruebas del contrato y de humo; (4) firma de Calidad sobre el resultado.

**Rollback:** volver a la versión anterior del registro, restaurar su peso, reiniciar y redesplegar la imagen anterior (objetivo: menos de 5 minutos, a ensayar en la fase 6).

**Monitoreo (umbrales de alerta propuestos):**

| Métrica | Alerta |
|---|---|
| Desacuerdo inspector–sistema (semanal) | Más de 1 de cada 10 piezas |
| Falsas alarmas (DEFECTO corregido a OK) | Más de 2 de cada 10 piezas buenas |
| Omisiones (OK corregido a DEFECTO y auditoría del 5 % de los OK) | Menos de 9 de cada 10 defectos detectados |
| Piezas con puntaje entre 0.10 y 0.50 (revisión manual) | Más del doble de la línea base |
| Distribución de confianza (PSI semanal) | PSI > 0.2 |
| Tasa de defectos por turno | Fuera de ±3σ |
| Latencia p95 | Más de 1 s |
| Salud de cámara y luz (patrón gris) | Caída de más de 20 % |
| Disponibilidad (`/health`) | Caída de más de 5 minutos |

El servicio marca al azar el 5 % de los OK para auditoría de QA (`AUDIT_RATE`, cabecera `X-Audit`), porque un defecto no visto no genera alerta.

## 7.4 Demostración de despliegue canario (puerto 9000)

Un servidor central reparte versiones a 10 máquinas simuladas; una de ellas (10 %) es canario.

- **Compuerta de la demo:** rechaza la candidata si baja el recall por foto, baja el recall de cajas más de 0.02, si las falsas alarmas superan el mayor entre 0.20 y las del modelo en producción, o si supera 1000 ms (p95) o 1024 MB.
- **Telemetría:** piezas, tasa de rechazo, confianza y tiempo de inferencia.
- **Rollback automático:** con al menos 30 piezas por grupo, si la tasa de rechazo difiere más de 20 puntos, la confianza cae más de 0.15 o el tiempo supera 1.5 veces; también si el canario no puede cargar el modelo.

| Medición de la compuerta (134 fotos) | YOLOv8n | YOLO11n |
|---|---|---|
| Recall por foto | 94.6 % | 89.1 % |
| Recall de cajas | 88.9 % | 82.2 % |
| Falsas alarmas | 9.5 % | 9.5 % |
| Latencia p95 | 171 ms | 112 ms |
| Memoria máxima | 214 MB | 236 MB |

> **Estas cifras no miden el desempeño real:** el conjunto no es independiente (probablemente incluye fotos de entrenamiento) y se midieron antes del filtro de partes. Sirven para mostrar cómo decide la compuerta.

El modelo defectuoso de la demo se creó **a propósito** (umbral 0.99). El simulador usa las fotos de `examples/`.

```bash
sudo bash 06-central/demo.sh up    # http://127.0.0.1:9000
```

La preparación (exportar a ONNX, medir y construir imágenes) está en [`06-central/README.md`](06-central/README.md).

**Captura 11:** panel con las 10 máquinas.

![Captura 11: panel de flota](report/figures/captura_11_panel_flota.png)

**Captura 12:** la compuerta rechaza YOLO11n.

![Captura 12: compuerta rechaza](report/figures/captura_12_compuerta_rechaza.png)

**Captura 13:** canario activo en una máquina.

![Captura 13: canario activo](report/figures/captura_13_canario_activo.png)

> 📷 **CAPTURA 14 (pendiente):** aviso de rollback automático e historial de eventos. Falta tomarla desde el panel del puerto 9000 con `demo.sh up` y guardarla como `report/figures/captura_14_rollback.png`.

# 8. Plan de desarrollo a 6 meses

El plan dura 24 semanas; las fases se traslapan y cada una termina con un criterio de salida acordado con IMACASA.

![Cronograma de 24 semanas](report/figures/cronograma_6_meses.png)

Hitos: H1 catálogo aprobado (sem. 4), H2 estación lista (sem. 7), H3 datos congelados (sem. 13), H4 modelo listo (sem. 16), H5 fin de producción asistida (sem. 20), H6 decisión de IMACASA (sem. 24).

| Mes | Fase | Entregables | Criterio de salida |
|---|---|---|---|
| 1 | Catálogo y protocolo | Catálogo de defectos con muestras límite, tolerancias, protocolo de captura, línea base de fallas, orden de compra del equipo | Aprobado por Calidad; κ de Cohen ≥ 0.6 entre dos inspectores sobre 50 fotos |
| 2 | Cabina, cámara y luz | Cabina, cámara, luz, calibración, ID de machetes, servicio Docker en el edge | Fotos repetibles (desplazamiento < 10 px; brillo del patrón gris varía < 10 %) |
| 3 | Fotos y etiquetas | Captura y etiquetado con doble revisión del 10 %, DVC, flujo con Label Studio; curva de aprendizaje en la semana 10 | Al menos 15 machetes de prueba por tipo de defecto; prueba congelada |
| 4 | Modelo de detección | Comparar detectores y detección de anomalías [4][5]; calibrar el umbral; medición geométrica | Recall ≥ 0.90 en la prueba fija y compuerta superada |
| 5 | Producción asistida | El sistema opina y QA decide; monitoreo; auditoría del 5 % de los OK | 4 semanas; desacuerdo ≤ 1 de cada 10 y ninguna omisión crítica |
| 6 | Servidor, manual y aceptación | Servidor de planta, respaldos, despliegue azul/verde, capacitación, manuales, prueba de vuelta atrás, informe de cierre con punto de equilibrio | Aceptación firmada por Gerencia y Calidad |

## 8.1 Del demo a producción

- **Demo (hoy):** muestra el flujo completo con 134 fotos de 8 machetes.
- **Piloto (meses 1 a 4):** se instala la estación y se construye el modelo; el inspector decide.
- **Producción asistida (mes 5):** el sistema opina y QA decide.
- **Aceptación (mes 6):** Gerencia elige: (A) mantener el modo asistido, (B) permitir que el sistema aparte piezas con las de baja confianza a revisión manual, (C) extender a PC08 y PC12, o (D) no continuar conservando datos y catálogo. El sistema no rechaza piezas por sí solo antes de eso.

**Criterios de aceptación (mes 6):** al menos 9 de cada 10 defectos detectados en la prueba fija (sostenido en las 4 semanas); 2 o menos falsas alarmas por cada 10 piezas buenas; desacuerdo con el inspector ≤ 1 de cada 10; veredicto en 1 s o menos; disponibilidad ≥ 95 % en horario de turno; 100 % de las piezas registradas con foto, fecha, veredicto, versión de modelo y respuesta de QA; manuales, capacitación y pruebas de restauración y vuelta atrás superadas.

## 8.2 Hardware y costos (estimados, por cotizar)

| Componente | Recomendación | Rango USD |
|---|---|---|
| Cámara industrial 5 MP, obturador global | Basler ace 2 o similar (≈ $1 515–1 679 de lista) | 1 500–1 700 |
| Lente C-mount | Enfoca el machete completo a distancia fija | 150–400 |
| Iluminación | Dos luces LED (difusa y rasante), carcasa IP65 | 190–1 000 |
| Cómputo edge | Jetson Orin Nano Super, SSD, caja y fuente | 400–600 |
| Pantalla, pedal, cables, fuente de cámara | Veredicto legible a 2 m y manos libres | 250–450 |
| Cabina opaca, cuna con topes y soporte | Fondo y luz constantes; taller local | 400–900 |
| UPS | Protege la base de datos de cortes y picos | 100–250 |
| **Subtotal equipo** | | **2 990–5 300** |

| Rubro del piloto (6 meses) | USD |
|---|---|
| Equipo de la estación | 2 990–5 300 |
| Importación (flete, arancel, IVA) | 500–1 300 |
| Instalación y puesta en marcha | 300–600 |
| Entrenamiento en la nube (≈ 100 h de GPU) | 50–150 |
| Personal (inspector, TI, ingeniero de IA medio tiempo) | 3 720–5 160 |
| **Total del piloto** (sin licencia de software) | **7 560–12 510** |

Mantenimiento: US$ 150–500 al año. Cada estación adicional: US$ 3 790–7 200. La licencia comercial de Ultralytics (AGPL-3.0) está por cotizar.

**Infraestructura:** inferencia en el edge (funciona sin internet y las imágenes no salen de planta), servidor de planta para historial y registro cuando haya varias estaciones, y GPU alquilada solo mientras se entrena. Herramientas: GitHub Actions, Docker, ONNX Runtime, DVC y MLflow.

## 8.3 Qué se necesita de IMACASA

Acceso a la línea (semana 1), a un punto eléctrico de 120 V con tierra y a un punto de red (unos 2 m² junto a Montaje); línea base de calidad (fallas por turno y costo por devolución); machetes defectuosos separados desde la semana 1 (meta de 600) y 500 machetes buenos durante la captura; un inspector de 2 a 4 horas por semana; muestras límite y tolerancias firmadas por Calidad; permiso de uso de las imágenes; un responsable de TI; y un suplente por rol.

## 8.4 Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Pocos defectos reales (llegar a 600 machetes) | Separar piezas desde la semana 1; guardar rechazos; priorizar tipos escasos; defectos inducidos solo en entrenamiento |
| Reflejos y cambios de luz | Cabina opaca, luz difusa y rasante, fondo mate, exposición fija, patrón gris |
| Criterios distintos entre inspectores | Muestras límite, κ ≥ 0.6 y doble etiquetado del 10 % |
| Retraso de importación | Pedido en la semana 1; cabina local en paralelo; cámara provisional |
| El modelo no alcanza la meta | Ampliar datos del tipo débil, ajustar meta con Calidad, mantener modo asistido |
| Fuga de datos que infla las métricas | Partición por machete y prueba fija sin ajustes |
| Defecto no detectado | QA decide en el piloto; auditoría de OK |
| Cambio de producto o cacha | Control de cambios con una semana de aviso; detectar drift y reentrenar |
| Cortes de energía y calor | UPS, carcasas IP65, ventilación |
| Licencia AGPL-3.0 de Ultralytics [1] | Decidir antes del piloto: licencia comercial u otro detector |
| Falla del túnel o del equipo | Operación local e inspección manual de respaldo |
| Dependencia de una sola persona | Suplente por rol y procedimientos escritos |

## 8.5 Siguientes pasos y mejoras futuras

- Separar `Falla` en clases (modo c).
- Probar recortes o más resolución para defectos pequeños.
- Añadir imágenes sin falla y partir los datos por machete.
- Anomalías para mal acabado; segmentación y calibración para medidas.
- **Captura y Label Studio (no implementado):** seleccionar piezas dudosas o corregidas, etiquetarlas, crear una nueva versión del dataset, reentrenar y pasar por la compuerta.

# 9. Datos necesarios para producción

Como referencia, MVTec AD usa del orden de cientos de imágenes buenas por categoría [4] y Ultralytics recomienda al menos 1500 imágenes y 10 000 instancias por clase [6]. Con captura controlada se propone empezar por debajo de esa recomendación y crecer según la curva de aprendizaje de la semana 10. Son estimaciones por validar.

## 9.1 Estimación por defecto (base del presupuesto y del cronograma)

3 vistas por machete; cada machete se cuenta una vez por su defecto principal; partición 70/15/15 **por machete físico**.

| Defecto | Machetes | Fotos | Entren. / val. / prueba | Argumento |
|---|---|---|---|---|
| Buenos (OK) | 500 | 1 500 | 350 / 75 / 75 | Cientos de buenos por categoría en la literatura; 75 de prueba miden falsas alarmas con ±9 puntos |
| Remache faltante | 150 | 450 | 105 / 22 / 23 | Posiciones fijas y aspecto consistente, pero pequeño: vista de unión y luz rasante |
| Óxido (cacha, remaches, hoja) | 200 | 600 | 140 / 30 / 30 | La más variable en forma, tono y extensión; se confunde con manchas y sombras |
| Mal ajuste o costura del mango | 150 | 450 | 105 / 22 / 23 | Sutil y sensible al ángulo; mayor ambigüedad entre inspectores |
| Ranuras u otras marcas en la hoja | 100 | 300 | 70 / 15 / 15 | Poco frecuente y heterogéneo: peor caso; una sola categoría |
| **Total** | **1 100** | **3 300** | **770 / 164 / 166** | 600 con defecto (420/89/91) y 500 buenos (350/75/75) |

**Conversión a machetes físicos:** 1 100 machetes × 3 vistas = 3 300 fotos, unas 137 veces más machetes distintos que las 8 piezas del demo. En 7 semanas son unos 160 machetes por semana (32 por día).

**Límites estadísticos:** la prueba fija tiene 91 machetes con defecto y 75 buenos; con 9 de cada 10 defectos detectados el intervalo de confianza del 95 % es de unos ±6 puntos, y con 15 falsas alarmas en 75 piezas buenas, de unos ±9. Por eso la aceptación se evalúa sobre los 91 defectos en conjunto y el recall por tipo solo se reporta.

**Protocolo de captura:** vista 1 cara A (luz difusa), vista 2 cara B (luz difusa) y vista 3 unión de hoja y cacha (luz rasante); fondo mate constante con regla de escala y patrón gris en cada foto; cada machete lleva etiqueta con código y todas sus fotos heredan el ID; bitácora con fecha, turno, inspector, tipo de defecto confirmado y si es natural o inducido (los inducidos, solo para entrenamiento).

**Cómo se evita la fuga de datos:** partición por machete (nunca por foto) calculada de forma determinista desde el ID; se descartan duplicados con huellas de imagen; la prueba fija solo sirve para decidir, nunca para ajustar hiperparámetros ni el umbral τ.

## 9.2 Referencia por punto de inspección (reporte técnico)

Un machete puede servir para varios puntos, así que las filas no se suman sin descontar repetidos; como mínimo harían falta 500 machetes distintos, si los OK se comparten y hay suficientes defectuosos. En mediciones, 0/30/70 significa nada para entrenar, 30 % para calibrar y 70 % para probar.

| Punto | Imágenes OK | Con defecto | Machetes OK / defectuosos | Split | Argumento |
|---|---|---|---|---|---|
| Mal acabado | 900 | 450 | 300 / 150 | 70/15/15 | Muy variable en forma y material |
| Mal remachado | 900 | 600 | 300 / 200 | 70/15/15 | Pequeño y con varias formas |
| Remaches con óxido | 600 | 450 | 200 / 150 | 70/15/15 | Color y textura; se confunde con sombras |
| Mal ajuste | 900 | 600 | 300 / 200 | 70/15/15 | Rendija fina en canto: peor caso |
| Desface de cacha | 300 | 150 | 100 / 50 | 0/30/70 | Medición: se calibra y valida |
| Largo fuera de tolerancia | 150 | 90 | 50 / 30 | 0/30/70 | Medición contra instrumento |
| Ancho fuera de tolerancia | 150 | 90 | 50 / 30 | 0/30/70 | Medición contra instrumento |
| Espesor | — | — | — | — | Instrumento |

# 10. Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| `01-ui/` | Interfaz de planta con las tres estaciones |
| `03-models/` | Peso, registro y evaluación |
| `05-mock-service/` | API, interfaz de inspección, Docker, túnel y pruebas |
| `06-central/` | Servidor de flota, compuerta, rollback y panel |
| `examples/` | Imágenes para la prueba en vivo |
| `experimentos/camila/` | Evidencia de otros modelos probados |
| `report/` | Figuras |
| `.github/workflows/` | Integración continua |

# Referencias

[1] G. Jocher, A. Chaurasia y J. Qiu, "Ultralytics YOLO", 2023. https://github.com/ultralytics/ultralytics

[2] Iterative, "DVC: Data Version Control". https://dvc.org/doc

[3] MLflow, "MLflow Model Registry". https://mlflow.org/docs/latest/model-registry.html

[4] P. Bergmann, M. Fauser, D. Sattlegger y C. Steger, "MVTec AD: A comprehensive real-world dataset for unsupervised anomaly detection", CVPR, 2019.

[5] K. Roth et al., "Towards total recall in industrial anomaly detection", CVPR, 2022.

[6] Ultralytics, "Tips for best training results". https://docs.ultralytics.com/yolov5/tutorials/tips_for_best_training_results

[7] ONNX Runtime. https://onnxruntime.ai
