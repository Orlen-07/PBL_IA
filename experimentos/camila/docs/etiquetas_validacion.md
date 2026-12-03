# Validación de etiquetas YOLO (P2 reducida)
Generado por `python tools/validate_labels.py`.

- Clases (`classes.txt`): 0=Cuchilla, 1=Falla, 2=Mango.
- Imágenes: 134 · labels: 134.
- Líneas con error (campos, id de clase, rango 0-1, tamaño nulo, duplicada): 0.
- Labels huérfanos: 0 · imágenes sin label: 0 · labels sin ninguna caja: 0.
- Cajas cuyos bordes salen de la imagen (centro y tamaño sí están en 0-1): 0.
- Imágenes sin ninguna caja de Falla: 42 de 134 (no grupales: 42 de 122; grupales: 0 de 12).

## Cajas por grupo final y clase
| Grupo | Imágenes | Sin Falla | Cuchilla | Falla | Mango |
|---|---|---|---|---|---|
| M01 | 18 | 8 | 16 | 23 | 14 |
| M02 | 20 | 8 | 18 | 18 | 13 |
| M03_04 | 33 | 12 | 27 | 30 | 26 |
| M05 | 24 | 3 | 22 | 23 | 15 |
| M06 | 10 | 2 | 10 | 17 | 10 |
| M07_08 | 17 | 9 | 17 | 11 | 9 |
| MULTI | 12 | 0 | 92 | 103 | 87 |
| Total | 134 | 42 | 202 | 225 | 174 |

`MULTI` = fotos grupales, fuera de train/val/test.
La validación es de formato: no comprueba que las cajas estén bien puestas.
