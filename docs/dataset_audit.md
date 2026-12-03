# Auditoría del dataset PC10 (montaje)
Fecha: 2026-12-02 · Fase P1 · Reproducir: `python tools/audit_dataset.py` (pillow, pillow-heif, imagehash, numpy)

## Archivos
- 134 imágenes JPEG (sin HEIC), 0 corruptas; 85 de 900x1600 y 49 de 1600x900; sin etiqueta EXIF de orientación.
- Nombres `<hash>-WhatsApp_Image_2026-11-13_at_<hora>.jpeg`: sin ID de machete. La hora no se asume como hora de captura.
- 0 duplicados exactos (sha256); 3 pares casi duplicados (pHash ≤ 8), todos dentro de un mismo grupo.
- Export YOLO de Label Studio (`images/`, `labels/`, `classes.txt`, `notes.json`); sin VOC, COCO ni carpetas por clase.
- Cajas: Falla 225, Cuchilla 202, Mango 174; 0 líneas inválidas. 92 fotos con Falla, 42 sin Falla.

## Machetes físicos (asignación manual con miniaturas: `tools/machete_groups.csv`)
| Grupo | Fotos | Con Falla | Cajas Falla | Confianza | Duda |
|---|---|---|---|---|---|
| M01 | 18 | 10 | 23 | media | mango de madera tipo pistola, dos tandas |
| M02 | 20 | 12 | 18 | baja | mango rojo; pueden ser 2 piezas |
| M03 | 21 | 16 | 23 | baja | límite con M04 |
| M04 | 12 | 5 | 7 | media | mango negro, hoja angosta |
| M05 | 24 | 21 | 23 | baja | hoja acanalada; probablemente 2 o más piezas |
| M06 | 10 | 8 | 17 | baja | gancho; la foto 0 puede ser otra pieza |
| M07 | 9 | 5 | 7 | baja | podría ser M08 |
| M08 | 8 | 3 | 4 | baja | podría ser M07 |
| MULTI | 12 | 12 | 103 | n/a | varios machetes por foto: no asignables, se excluyen de los splits |

## Entradas del Gate G1
| Entrada | Valor |
|---|---|
| N_img | 134 (122 de una pieza + 12 grupales) |
| N_machetes | 8 (estimado; las grupales muestran unas 8 a 9 piezas) |
| Estado de etiquetas | cajas |
| n_ok_machetes | **0** |
| n_def_machetes | **8** |
| n_cajas_falla | 225 (122 sin las fotos grupales) |

**Resultado:** se activa `n_ok_machetes < 10` ⇒ 🛑 detenerse y consultar. Ver `decisions/001-alcance.md`.

## Límites
- "Sin Falla" en una foto no significa pieza OK: es una vista donde no se anotó falla.
- No se verificó la calidad de las cajas ni qué defecto representa `Falla`.
