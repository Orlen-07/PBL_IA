# Inspección visual de defectos asistida por IA · PC10 Montaje · IMACASA

**Ingeniería de la IA · Entrega 2 · Plan de desarrollo**

| | |
|---|---|
| Equipo | PC10, Montaje, Grupo 6 |
| Integrantes | Enrique Adonay, Camila Jovel, Lucy Guerra, Oliver Rivera |
| Repositorio | https://github.com/Orlen-07/PBL_IA |
| URL del túnel | https://slush-poise-commotion.ngrok-free.dev/ |
| Credenciales (Basic) | ⟨completar SOLO en el PDF; no subir a GitHub⟩ |

## Resumen

Demo funcional que recibe la foto de un machete, responde **OK** o **DEFECTO** y encierra las regiones defectuosas. Incluye una API en Docker, interfaces web, integración continua y una demostración de despliegue canario sobre una flota simulada. El modelo ilustra el flujo: **no está validado para decidir solo en producción**.

# 1. Alcance del detector: modo (b), detección y localización

El sistema responde OK o DEFECTO y marca cada región defectuosa, sin decir de qué defecto se trata.

**Justificación.** Las etiquetas actuales tienen una sola clase de defecto, `Falla`; las otras dos (`Cuchilla`, `Mango`) son partes de la pieza. Localizar ayuda a QA a revisar el punto señalado. Pasar al modo (c) exige reetiquetar por tipo de defecto y reunir suficientes ejemplos de cada uno.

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

> 📷 **CAPTURA 1:** `/health` (200) e `/info` sin credenciales (401), por la URL pública.

> 📷 **CAPTURA 2:** `/info` con credenciales (200), ocultando la clave.

> 📷 **CAPTURA 3:** `/predict` con su respuesta JSON.

# 3. Demo del modelo de visión

## 3.1 Pipeline

1. **Entrada:** validación del archivo (máximo 10 MB), orientación EXIF y conversión a RGB.
2. **Preproceso:** escalado con relleno a 960 px.
3. **Modelo:** YOLOv8n ajustado, 100 épocas [1].
4. **Postproceso:** supresión de no máximos, solo cajas `Falla`, umbral 0.25 y solo las que caen (al menos 50 %) sobre una `Cuchilla` o un `Mango` detectado; si no se detecta ninguna parte, se conservan todas.
5. **Respuesta:** DEFECTO si queda al menos una caja. `confidence` es el mayor puntaje; si es OK, 1 menos el mayor puntaje bajo el umbral. No es una probabilidad calibrada.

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

Otros experimentos con YOLO11n, evaluados con particiones por grupo, se conservan como evidencia en [`experimentos/camila/`](experimentos/camila/). No son comparables directamente con la tabla anterior.

**Limitaciones:** la partición fue por foto y no por machete, así que las cifras pueden ser optimistas; no hay conjunto de prueba independiente; las métricas no se midieron sobre el peso final desplegado; la localización es débil; las cifras de esta tabla se midieron antes del filtro de partes del postproceso.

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

> 📷 **CAPTURA 4:** pantalla de acceso.

> 📷 **CAPTURA 5:** "Inspeccionar" con una pieza y sus cajas.

> 📷 **CAPTURA 6:** "Historial".

> 📷 **CAPTURA 7:** "Indicadores".

> 📷 **CAPTURA 8:** "Modelo".

## 4.2 Interfaz de planta (puerto 8100)

PC10 usa el modelo real; PC08 y PC12 son simulados.

> 📷 **CAPTURA 9:** tablero de las tres estaciones.

# 5. Implementación en planta

**Enfoque:** cabina fija fuera de línea en PC10. Para la primera fase se descarta la estación sobre banda (obliga a sincronizar el disparo y controlar vibración) y la app móvil (no controla luz ni distancia).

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
| Quién opera | Personal de QA |
| Dónde | Puesto fijo junto a PC10, fuera de la línea |
| Captura | Cara A, voltear, cara B y una vista de canto para la cacha |
| Veredicto | Texto y color, legible a 2 m; DEFECTO si lo es cualquier vista |
| Conexión | Cámara por cable al mini PC, que ejecuta el servicio |
| Ergonomía | Cuna a la altura del codo y pedal para tener las manos libres |
| Contingencia | Si el servicio no responde, QA inspecciona a mano y lo registra |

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

Las tres estaciones comparten el contrato `/predict` y cambian el modelo y la configuración. El desface de cacha usa lógica común en PC10 y PC12.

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

> 📷 **CAPTURA 10:** ejecución del CI en verde en GitHub Actions.

**Despliegue sin caída (propuesto):** dos contenedores (azul y verde) detrás de un proxy. Se levanta la versión nueva en paralelo, se ejecuta `smoke_test.py`, se cambia el destino y se conserva la anterior para volver. El demo usa un solo contenedor, así que reiniciarlo interrumpe unos segundos.

## 7.2 Versionado y reproducibilidad

- `03-models/registry.json` guarda versión, SHA-256 del peso, versión de datos y parámetros.
- Cada predicción queda en `predictions.jsonl` con `request_id`, hash de la imagen, versión de modelo y de datos.
- La versión de datos es un hash del contenido (fotos, etiquetas y `classes.txt`), calculado con `scripts/data_version.py`.
- Los modelos pueden exportarse a ONNX [7] con un archivo de configuración (clases, resolución, umbrales y versión). Los paquetes de la demo no se versionan en Git.
- **Pendiente:** DVC para datos [2] y registro de modelos de MLflow [3].

## 7.3 Política de reentrenamiento

**Disparador (lo primero que ocurra):** 200 piezas nuevas confirmadas; PSI de confianza mayor que 0.2 (`scripts/drift.py`); desacuerdo de QA mayor que 10 % en una semana; cambio de producto, cacha o iluminación; o revisión trimestral.

**Datos:** QA confirma el veredicto (`/feedback`) y un etiquetador corrige las cajas de los errores. Todas las fotos de un machete van a una sola partición. El conjunto de prueba se congela y no se usa para entrenar ni para elegir el umbral.

**Compuerta champion/challenger (propuesta para producción, `scripts/gate.py`):** mismo conjunto de prueba; recall ≥ 0.90 y no menor que el del modelo actual; falsas alarmas ≤ máximo(0.20, actual); mAP50 no baja más de 0.02. El modelo actual **no alcanza** el recall 0.90 en la evaluación de la sección 3.2.

**Rollback:** volver a la versión anterior del registro, restaurar su peso y reiniciar.

**Monitoreo:** confianza por pieza, tasa de defecto, piezas con puntaje entre 0.10 y 0.50 marcadas para revisión y desacuerdos de QA. Además, el servicio marca al azar el 5 % de los OK para auditoría de QA (`AUDIT_RATE`, cabecera `X-Audit`), porque un defecto no visto no genera alerta.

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

> 📷 **CAPTURA 11:** panel con las 10 máquinas.

> 📷 **CAPTURA 12:** la compuerta rechaza YOLO11n.

> 📷 **CAPTURA 13:** canario activo en una máquina.

> 📷 **CAPTURA 14:** aviso de rollback automático e historial de eventos.

# 8. Plan de desarrollo a 6 meses

| Mes | Fase | Entregables | Criterio de salida |
|---|---|---|---|
| 1 | Definición | Catálogo de defectos con muestras límite, tolerancias, protocolo de captura | Firmado por Calidad |
| 2 | Montaje de captura | Cabina, cámara, luz, calibración, ID de machetes | Fotos repetibles |
| 3 | Datos | Etiquetado con doble revisión en una muestra, DVC, flujo con Label Studio | Meta de datos de fase 1 y prueba congelada |
| 4 | Modelo v3 | Comparar detector y detección de anomalías [4][5]; medición geométrica | Recall ≥ 0.90 en prueba fija |
| 5 | Piloto en sombra | El sistema opina y QA decide; monitoreo | 4 semanas con desacuerdo medido |
| 6 | Producción asistida | Servidor, despliegue azul/verde, capacitación, manual | Aceptación de IMACASA |

## 8.1 Del demo a producción

- **Demo (hoy):** muestra el flujo completo.
- **Piloto:** el sistema opina y QA decide.
- **Producción asistida:** solo después de superar la compuerta en el piloto. El sistema no rechaza piezas por sí solo antes de eso.

## 8.2 Hardware (rangos estimados, por cotizar)

| Componente | Recomendación | Rango USD |
|---|---|---|
| Cámara | Industrial de 5 a 12 MP, obturador global, lente fijo | 300–900 |
| Iluminación | Domo o barras difusas más luz rasante | 150–600 |
| Cabina, cuna, regla, pedal | Perfil de aluminio y paneles opacos | 150–400 |
| Cómputo edge | Mini PC x86 de 16 GB o Jetson Orin Nano | 300–800 |
| Monitor | 21 a 24 pulgadas | 100–200 |

**Infraestructura:** inferencia en el edge (funciona sin internet y las imágenes no salen de planta), servidor de planta para historial y registro, y GPU alquilada o bajo demanda para entrenar. Herramientas: GitHub Actions, Docker, ONNX Runtime, DVC y MLflow.

## 8.3 Qué se necesita de IMACASA

Acceso a la línea, a un punto eléctrico y de red; machetes buenos y defectuosos (incluidos los rechazados); un inspector de 2 a 4 horas por semana; tolerancias y muestras límite; permiso de uso de las imágenes; y un responsable de TI.

## 8.4 Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Pocos defectos reales | Guardar rechazos; anomalías entrenadas con piezas OK |
| Reflejos y cambios de luz | Cabina opaca, luz difusa, exposición fija |
| Criterios distintos entre inspectores | Muestras límite y doble etiquetado |
| Defecto no detectado | QA decide en el piloto; auditoría de OK |
| Cambio de producto o cacha | Detectar drift y recolectar antes de activar |
| Licencia AGPL-3.0 de Ultralytics [1] | Decidir antes del piloto: licencia comercial u otro detector |
| Falla del túnel o del equipo | Operación local e inspección manual de respaldo |

## 8.5 Siguientes pasos y mejoras futuras

- Separar `Falla` en clases (modo c).
- Probar recortes o más resolución para defectos pequeños.
- Añadir imágenes sin falla y partir los datos por machete.
- Anomalías para mal acabado; segmentación y calibración para medidas.
- **Captura y Label Studio (no implementado):** seleccionar piezas dudosas o corregidas, etiquetarlas, crear una nueva versión del dataset, reentrenar y pasar por la compuerta.

# 9. Datos necesarios para producción

Como referencia, MVTec AD usa del orden de cientos de imágenes buenas por categoría [4] y Ultralytics recomienda al menos 1500 imágenes y 10 000 instancias por clase [6]. Con captura controlada se propone empezar por debajo de esa recomendación y crecer según las curvas de aprendizaje. Son estimaciones por validar.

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

**Conversión:** machetes = imágenes / 3 tomas útiles por machete y punto. Un machete puede servir para varios puntos, así que las filas no se suman sin descontar repetidos; como mínimo harían falta 500 machetes distintos, si los OK se comparten y hay suficientes defectuosos. En mediciones, 0/30/70 significa nada para entrenar, 30 % para calibrar y 70 % para probar. La partición es **por machete físico**.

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
