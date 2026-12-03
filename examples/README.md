# Imágenes de ejemplo para la prueba en vivo

Copien aquí fotos reales (las del dataset). Candidatas según la validación cruzada de YOLOv8n:

| Nombre sugerido | id | Archivo original (sin el prefijo de Kaggle/Roboflow) | Resultado en validación |
|---|---|---|---|
| defecto_1.jpg | im022 | WhatsApp_Image_2026-11-13_at_10.13.40_AM.jpeg (prefijo 9c7510d8) | acierto (0.87) |
| defecto_2.jpg | im108 | WhatsApp_Image_2026-11-13_at_10.17.42_AM.jpeg (23be051b) | acierto (0.83) |
| falla_no_vista.jpg | im099 | WhatsApp_Image_2026-11-13_at_10.17.39_AM.jpeg (b86c978c) | no detectó (0.02) |
| falsa_alarma.jpg | im012 | WhatsApp_Image_2026-11-13_at_10.13.33_AM_3.jpeg (4e8fe2fd) | falsa alarma (0.29) |
| ok_1.jpg | im058 | WhatsApp_Image_2026-11-13_at_10.13.47_AM.jpeg (b526fa22) | OK (0.002) |

El peso final puede responder distinto que en la validación (probablemente se entrenó con todas las fotos).
Prueben cada una antes de la presentación.
