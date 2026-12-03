# Guía de anotación PC10 — BORRADOR (sin firmar)

> Las anotaciones ya existían (export YOLO de Label Studio). Aún no sabemos con qué criterio se hicieron. Nada de lo marcado **POR CONFIRMAR** debe citarse como criterio del proyecto.

Formato: un `.txt` por imagen, una caja por línea: `clase x_centro y_centro ancho alto`, normalizado 0-1.

| id | Clase | Definición | Estado | Uso |
|---|---|---|---|---|
| 0 | `Cuchilla` | Pendiente | POR CONFIRMAR con quien anotó | se entrena; nunca cuenta como defecto (D5) |
| 1 | `Falla` | Pendiente | POR CONFIRMAR con quien anotó | única clase de defecto (D5) |
| 2 | `Mango` | Pendiente | POR CONFIRMAR con quien anotó | se entrena; nunca cuenta como defecto (D5) |

## Preguntas para quien anotó
1. ¿Qué condiciones se marcaron como `Falla`? El plan (P2) propone revisar: mal remachado, desface de cacha, mal ajuste hoja-cacha, óxido en remaches, mal acabado. **No está confirmado que se hayan usado.**
2. ¿Qué se decidió NO marcar (marcas de uso, suciedad, reflejos)?
3. Defectos juntos o repetidos: ¿una caja por defecto o una que los agrupe?
4. ¿Dónde empiezan y terminan las cajas de `Cuchilla` y `Mango`? ¿Los remaches van dentro de `Mango`?
5. ¿Se anotaron todos los objetos visibles en todas las fotos? (En las 122 fotos de una pieza hay 110 cajas de `Cuchilla` y 87 de `Mango`.)
6. Las 42 fotos sin `Falla`: ¿se revisaron y no se ve falla, o quedaron sin revisar?

## Pendiente
- Ejemplos límite y contraejemplos (tras responder las preguntas).
- Revisión cruzada del 20 % por una segunda persona, con IoU entre anotadores.
- Firma de quien anotó y de quien revisó.
