# Servicio de inferencia PC10 (YOLOv8n, modo b)

| Endpoint | Auth | Respuesta |
|---|---|---|
| `GET /health` | no | `{"status":"ok"}` |
| `GET /info` | sí | equipo, estación, modo, modelo, versión, SHA-256, versión de datos, timestamp |
| `POST /predict` (campo `file`) | sí | `verdict`, `confidence`, `mode`, `detections[{bbox,score}]`, `image_size`, `inference_ms` |
| `POST /feedback` | sí | QA confirma o corrige un veredicto (`request_id`, `true_verdict`) |
| `GET /stats` | sí | piezas, tasa de defecto, % a revisión, desacuerdos de QA, auditorías (`audit_n`) y sus desacuerdos |
| `GET /history` | sí | todas las inspecciones registradas, con la respuesta de QA (`?limit=`, 20000 por defecto) |
| `GET /` | no (la API pide credenciales) | interfaz web de demostración |

Auth: HTTP Basic (`API_USER`/`API_PASS`) o `Bearer INFO_TOKEN`.

Postproceso: una caja `Falla` solo cuenta si cae (al menos 50 %) sobre una `Cuchilla` o un `Mango` detectado; si no se detecta ninguna parte, se conservan todas. Cabeceras de trazabilidad en `/predict`: `X-Request-ID`, `X-Model-Version`, `X-Needs-Review` (puntaje entre `REVIEW_LOW` y `REVIEW_HIGH`) y `X-Audit` (auditoría al azar de OK; fracción `AUDIT_RATE`, 0.05 por defecto, 0 la apaga).

```bash
cd 05-mock-service
cp .env.example .env        # cambiar las claves
docker compose up --build -d
python smoke_test.py http://localhost:8000 pc10:<clave> <imagen.jpg>
./run-tunnel.sh             # ngrok; './run-tunnel.sh backup' usa cloudflared
```

Windows: `iniciar-mock-docker.bat` y `iniciar-tunel.bat` (generan claves en `.env` si faltan).

Pruebas sin Docker: `pip install -r requirements-dev.txt && ruff check . && python -m pytest -q`

Scripts útiles (`scripts/`):
- `data_version.py carpeta_dataset`: versión de datos `ds-…` por contenido (fotos, etiquetas y `classes.txt`).
- `eval_part_filter.py peso.pt carpeta_dataset`: mide el veredicto sin y con el filtro de partes e indica qué fotos cambian.
