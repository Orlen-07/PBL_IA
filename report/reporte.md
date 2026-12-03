---
title: "Inspección visual de defectos asistida por IA · PC10 Montaje · IMACASA"
subtitle: "Entrega 2 · Plan de desarrollo"
lang: es
---

**Equipo:** Planta (G2), número ⟨completar⟩ · **Integrantes:** ⟨completar⟩
**Repositorio:** https://github.com/Orlen-07/PBL_IA
**URL del túnel:** ⟨completar⟩ · **Credenciales:** ⟨usuario / contraseña⟩

# 1. Alcance del detector: modo (b), detección y localización

El sistema responde OK o DEFECTO y encierra cada región defectuosa. No dice de qué defecto se trata porque las etiquetas actuales tienen una sola clase de defecto, `Falla` (las otras dos clases, `Cuchilla` y `Mango`, son partes de la pieza). Pasar a modo (c) exige reetiquetar por tipo y juntar suficientes instancias de cada uno.

Datos del demo: 134 fotos, 92 con falla, 225 cajas de falla. Son fotos sin iluminación controlada.

**Fuera del alcance del demo:** largo, ancho y desface (requieren captura calibrada y medición), espesor (instrumento). Un veredicto OK significa "no se vio una falla como las del entrenamiento", no "pieza conforme".

# 2. Modelo

## 2.1 Pipeline

1. Preproceso: validación del archivo (máx. 10 MB), orientación EXIF, RGB; escalado con relleno a 960 px.
2. Modelo: YOLOv8n ajustado (100 épocas) [1].
3. Postproceso: supresión de no máximos; solo cajas `Falla`; umbral 0.25.
4. Respuesta: DEFECTO si hay al menos una caja; `confidence` es el mayor puntaje. Si es OK, `confidence` = 1 − mayor puntaje bajo el umbral. No es una probabilidad calibrada.

## 2.2 Comparación YOLOv8n vs YOLO11n

Promedio de 3 semillas, partición 70/30. Matriz de confusión: suma de las 3 particiones de prueba (134 predicciones), umbral 0.25.

| Métrica | YOLOv8n | YOLO11n |
|---|---|---|
| AUROC por imagen | 0.909 ± 0.037 | 0.913 ± 0.049 |
| Recall | **0.86** | 0.73 |
| Falsas alarmas sobre piezas buenas | 0.21 | **0.09** |
| TP / FP / FN / TN | 79 / 9 / 13 / 33 | 67 / 4 / 25 / 38 |
| mAP50 de `Falla` | 0.465 ± 0.197 | 0.458 ± 0.148 |

![Comparación](figures/comparacion.png)

**Lectura:** los dos modelos son prácticamente equivalentes en capacidad de separar piezas (AUROC y mAP50 dentro de la desviación). La diferencia a 0.25 es sobre todo de punto de operación: YOLO11n con umbral 0.10 da recall 0.87 y falsas alarmas 0.26, casi igual que YOLOv8n a 0.20. **Elegimos YOLOv8n** porque al umbral fijado deja escapar la mitad de defectos (13 contra 25), y en calidad un defecto que pasa cuesta más que una revisión extra.

**Limitaciones de la evaluación:** (a) la partición fue por foto, no por machete físico, así que puede haber fuga y las cifras pueden ser optimistas; (b) no hay conjunto de prueba independiente; (c) las cifras vienen de la validación y no del peso final desplegado; (d) la latencia de 11 ms se midió en GPU de Kaggle, no en el equipo del demo; (e) la localización es débil (mAP50 ≈ 0.47).

## 2.3 Ejemplos en el servicio

⟨Pegar, generados con `scripts/demo_examples.py`: un caso OK, uno con defecto y uno que falle; cada uno con su JSON e imagen con cajas.⟩

Fallas observadas en validación: cavidad oscura sobre cacha negra texturizada no detectada (bajo contraste); defectos pequeños en vista de canto no detectados; falsa alarma en una cacha de madera sin etiqueta de falla. Causas probables: pocas fotos de esas vistas, luz no controlada y una clase `Falla` que mezcla apariencias muy distintas.

# 3. Arquitectura e integración de las 3 estaciones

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
  E1 & E2 & E3 --> S[(Servidor de planta: resultados, imágenes, registro de modelos)]
  S --> UI[UI web: tablero e historial]
  UI --> QA[QA confirma o corrige]
  QA --> S
  S --> T[Reentrenamiento y compuerta] --> E1 & E2 & E3
```

Las tres estaciones comparten el mismo contrato `/predict` y cambian solo el peso y la configuración (`STATION`, `MODEL_PATH`). El desface de cacha usa un código común en PC10 y PC12. **Implementado:** servicio PC10, UI conectada a él (PC10), simulador para PC08 y PC12. **Propuesto:** servidor central, PostgreSQL y almacenamiento de objetos.

# 4. Implementación en planta

**Enfoque:** cabina fija fuera de línea en PC10. Se descarta la estación sobre banda para la primera fase (obliga a sincronizar disparo y controlar vibración) y la app móvil (no controla luz ni distancia).

```mermaid
flowchart TB
  QA[Operario de QA] -->|1. coloca en la cuna| CUNA
  subgraph CABINA[Cabina opaca]
    CAM[Cámara cenital] --- LUZ[Luz difusa + luz rasante]
    CUNA[Cuna con topes y regla de escala]
  end
  BTN[Botón o pedal] -->|2. dispara| CAM
  CAM -->|3. imagen por cable| EDGE[Mini PC con Docker]
  EDGE -->|4. veredicto y cajas| MON[Monitor: verde OK / rojo DEFECTO]
  MON -->|5. confirma o corrige| QA
  EDGE --> SRV[(Historial)]
```

Ciclo por pieza: colocar cara A, disparar, voltear, disparar cara B; la pieza es DEFECTO si lo es cualquiera de las vistas (más una vista de canto para la cacha). Ergonomía: cuna a altura de codo, pedal para tener las manos libres, veredicto legible a 2 m y con texto además de color. Si el servicio no responde, QA inspecciona a mano y lo registra.

# 5. MLOps

## 5.1 CI/CD

`.github/workflows/ci.yml` corre en cada push: linter (ruff), pruebas del contrato, del postproceso y de la compuerta; construye la imagen; levanta el contenedor con el modelo real y prueba `/predict`; prueba el backend y compila la UI.

**Despliegue sin caída (propuesto):** proxy inverso delante de dos contenedores (azul/verde). Se levanta la versión nueva en paralelo, se ejecuta `smoke_test.py`, se cambia el destino del proxy y se conserva la anterior para volver. El demo actual usa un solo contenedor, así que reiniciarlo sí interrumpe unos segundos.

## 5.2 Versionado y reproducibilidad

Implementado: `03-models/registry.json` (versión, SHA-256 del peso, versión de datos, parámetros). `/info` reporta esos campos y cada predicción queda en `predictions.jsonl` con `request_id`, hash de la imagen y versión. Así, dado un veredicto, se sabe qué modelo y datos lo produjeron.
La versión de datos es el hash del índice del dataset (`eval/dataset_index.csv`), no del contenido de las fotos.
Plan: DVC para fotos y etiquetas [2] y registro de modelos de MLflow [3].

## 5.3 Política de reentrenamiento

- **Disparador (lo primero que ocurra):** 200 piezas nuevas confirmadas; PSI de confianza > 0.2 (`scripts/drift.py`); desacuerdo de QA > 10 % en una semana; cambio de producto, cacha o iluminación; revisión trimestral.
- **Datos:** QA confirma el veredicto (`/feedback`); un etiquetador dibuja las cajas de los errores. Cada machete lleva ID y todas sus fotos van a una sola partición. El conjunto de prueba se congela y nunca se usa para entrenar ni para elegir umbral.
- **Compuerta champion/challenger (`scripts/gate.py`):** mismo conjunto de prueba; recall ≥ 0.90 y ≥ el del champion; falsas alarmas ≤ max(0.20, champion); mAP50 no baja más de 0.02. El umbral se elige en validación.
- **Rollback:** `gate.py rollback`, restaurar el peso anterior y reiniciar.
- **Monitoreo:** `/stats` (tasa de defecto, % a revisión, desacuerdos). Van a revisión manual las piezas con puntaje máximo entre 0.10 y 0.50. Además, auditar al azar 5 % de los OK, porque un defecto no visto no genera alerta.

El champion actual **no** cumple todavía el recall 0.90: es un demo, no apto para decidir solo en producción.

# 6. Plan de desarrollo a 6 meses

| Mes | Fase | Entregables | Criterio de salida |
|---|---|---|---|
| 1 | Definición | Catálogo de defectos con muestras límite, tolerancias, protocolo de captura | Firmado por Calidad |
| 2 | Montaje de captura | Cabina, cámara, luz, calibración; IDs de machete | Fotos repetibles |
| 3 | Datos | Etiquetado con doble revisión en una muestra; DVC | Meta de datos de fase 1; prueba congelada |
| 4 | Modelo v3 | Comparar detector y detección de anomalías [4][5]; medición geométrica | Recall ≥ 0.90 en prueba fija |
| 5 | Piloto en sombra | El sistema opina, QA decide; monitoreo | 4 semanas con desacuerdo medido |
| 6 | Producción asistida | Servidor, despliegue azul/verde, capacitación, manual | Aceptación de IMACASA |

**Demo → piloto → producción:** el sistema no rechaza piezas por sí solo hasta superar la compuerta en el piloto.

**Siguientes pasos de visión:** separar `Falla` en clases (modo c); probar recortes o mayor resolución para defectos pequeños; añadir imágenes sin falla; anomalías para mal acabado; segmentación y calibración para medidas.

## 6.1 Hardware (rangos estimados, por cotizar)

| Componente | Recomendación | Rango USD |
|---|---|---|
| Cámara | Industrial de 5 a 12 MP, global shutter, lente fijo | 300–900 |
| Iluminación | Difusa tipo domo o barras con difusor + rasante | 150–600 |
| Cabina, cuna, regla, pedal | Perfil de aluminio y paneles opacos | 150–400 |
| Cómputo edge | Mini PC x86 (16 GB) o Jetson Orin Nano | 300–800 |
| Monitor | 21 a 24 pulgadas | 100–200 |

**Infraestructura:** inferencia en el edge (funciona sin internet y las imágenes no salen de planta); servidor de planta para historial y registro; entrenamiento en GPU alquilada o bajo demanda. Herramientas: GitHub Actions, Docker, DVC, MLflow.

## 6.2 Qué se necesita de IMACASA

Acceso a la línea y a un punto eléctrico y de red; machetes buenos y defectuosos (incluidos rechazados que hoy se desechan); un inspector 2 a 4 horas por semana; tolerancias y muestras límite; permiso de uso de las imágenes; responsable de TI.

## 6.3 Riesgos

| Riesgo | Mitigación |
|---|---|
| Pocos defectos reales | Guardar rechazos; anomalías entrenadas con OK |
| Reflejos en la hoja y cambios de luz | Cabina opaca, luz difusa, exposición fija |
| Criterio distinto entre inspectores | Muestras límite y doble etiquetado |
| Defecto no visto (falso OK) | QA decide en piloto; auditoría de OK |
| Modelo nuevo de cacha o producto | Detectar drift; recolectar antes de activar |
| Licencia AGPL-3.0 de Ultralytics [1] | Decidir antes del piloto: licencia comercial u otro detector |
| Falla del túnel o del equipo | Operación local; inspección manual de respaldo |

# 7. Datos para producción

Referencias de magnitud: MVTec AD usa del orden de cientos de imágenes buenas por categoría [4]; Ultralytics recomienda ≥ 1500 imágenes y ≥ 10 000 instancias por clase [6]. Con captura controlada proponemos empezar por debajo de esa recomendación y crecer según las curvas de aprendizaje. Las cifras son estimaciones a validar.

| Punto (PC10) | Imágenes OK | Con defecto | Machetes OK / defectuosos | Split | Argumento |
|---|---|---|---|---|---|
| Mal acabado | 900 | 450 | 300 / 150 | 70/15/15 | Muy variable en forma y material |
| Mal remachado | 900 | 600 | 300 / 200 | 70/15/15 | Pequeño y con varias formas (falta, hundido, saliente) |
| Remaches con óxido | 600 | 450 | 200 / 150 | 70/15/15 | Color y textura; confusión con sombras |
| Mal ajuste | 900 | 600 | 300 / 200 | 70/15/15 | Rendija fina en canto: peor caso |
| Desface de cacha | 300 | 150 | 100 / 50 | 0/30/70 | Medición: se valida, no se entrena |
| Largo fuera de tolerancia | 150 | 90 | 50 / 30 | 0/30/70 | Medición contra instrumento |
| Ancho fuera de tolerancia | 150 | 90 | 50 / 30 | 0/30/70 | Medición contra instrumento |
| Espesor | — | — | — | — | Instrumento |

Conversión: machetes = imágenes / 3 tomas útiles por machete y punto. Un mismo machete puede servir para varios puntos, así que las filas no se suman sin descontar repetidos; como mínimo hacen falta 500 machetes distintos (la fila mayor), siempre que los OK se compartan y haya defectuosos suficientes. En las mediciones, "0/30/70" es calibración y prueba, sin entrenamiento. La partición es **por machete físico**.

# Referencias

[1] G. Jocher, A. Chaurasia y J. Qiu, "Ultralytics YOLO", 2023. https://github.com/ultralytics/ultralytics
[2] Iterative, "DVC: Data Version Control". https://dvc.org/doc
[3] MLflow, "MLflow Model Registry". https://mlflow.org/docs/latest/model-registry.html
[4] P. Bergmann, M. Fauser, D. Sattlegger y C. Steger, "MVTec AD: A comprehensive real-world dataset for unsupervised anomaly detection", CVPR, 2019.
[5] K. Roth et al., "Towards total recall in industrial anomaly detection", CVPR, 2022.
[6] Ultralytics, "Tips for best training results". https://docs.ultralytics.com/yolov5/tutorials/tips_for_best_training_results
