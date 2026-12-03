# Servicio de inferencia PC10 (YOLOv8n, modo b)

| Endpoint | Auth | Respuesta |
|---|---|---|
| `GET /health` | no | `{"status":"ok"}` |
| `GET /info` | sí | equipo, estación, modo, modelo, versión, SHA-256, versión de datos, timestamp |
| `POST /predict` (campo `file`) | sí | `verdict`, `confidence`, `mode`, `detections[{bbox,score}]`, `image_size`, `inference_ms` |
| `POST /feedback` | sí | QA confirma o corrige un veredicto (`request_id`, `true_verdict`) |
| `GET /stats` | sí | piezas, tasa de defecto, % a revisión, desacuerdos de QA |
| `GET /history` | sí | todas las inspecciones registradas, con la respuesta de QA (`?limit=`, 20000 por defecto) |
| `GET /` | no (la API pide credenciales) | interfaz web de demostración |

Auth: HTTP Basic (`API_USER`/`API_PASS`) o `Bearer INFO_TOKEN`.

```bash
cd 05-mock-service
cp .env.example .env        # cambiar las claves
docker compose up --build -d
python smoke_test.py http://localhost:8000 pc10:<clave> <imagen.jpg>
./run-tunnel.sh             # ngrok; './run-tunnel.sh backup' usa cloudflared
```

Windows: `iniciar-mock-docker.bat` y `iniciar-tunel.bat` (generan claves en `.env` si faltan).

Pruebas sin Docker: `pip install -r requirements-dev.txt && ruff check . && python -m pytest -q`
