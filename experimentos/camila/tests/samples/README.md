# Imágenes de muestra

Copias reducidas (lado mayor 800 px) de fotos del dataset, sin personas ni manos. La categoría sale de las predicciones **fuera de pliegue** de v0.2 (modelos que no vieron la foto).

**El modelo final (`models/v0.2/best.pt`, el que usa el servicio) entrenó con estas fotos.** Su respuesta aquí no mide cómo generaliza: puede acertar donde el modelo de pliegue falló.

| Archivo | Grupo | Foto original (prefijo) | Caso fuera de pliegue | Servicio (modelo final) |
|---|---|---|---|---|
| `01_falla_detectada.jpg` | M01 | `41a1b293` | Falla detectada: 2 de 2 cajas | DEFECTO |
| `02_vista_sin_falla_ok.jpg` | M02 | `58a97633` | Vista sin `Falla` anotada, sin alarma | OK |
| `03_falla_no_detectada.jpg` | M07_08 | `a83bd47a` | Falla **no** detectada: 0 de 2 cajas | DEFECTO (ya la había visto) |
| `04_falsa_alarma.jpg` | M06 | `4f4ac517` | Falsa alarma: vista sin `Falla` anotada | DEFECTO (falsa alarma) |

El caso 02 se rotula **"vista sin Falla detectada, no pieza certificada buena"** (Adenda B).
