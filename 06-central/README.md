# Flota y despliegue canario (demo, estación PC10)

Todos los comandos se ejecutan desde la raíz del repo (Linux).

## 1. Exportar los modelos a ONNX (una vez)
Descomprime `results.zip` fuera del repo y ubica `modelo_yolo11n.pt`.

```bash
docker build -t pc10-export -f 05-mock-service/Dockerfile.export 05-mock-service
alias exp='docker run --rm --user $(id -u):$(id -g) -v "$PWD":/repo pc10-export'
exp python 05-mock-service/scripts/export_onnx.py 03-models/best.pt 2.0.0 yolov8n-falla ds-5780ce9fb5eb 06-central/models
cp /ruta/a/modelo_yolo11n.pt 06-central/models/yolo11n.pt
exp python 05-mock-service/scripts/export_onnx.py 06-central/models/yolo11n.pt 2.1.0 yolo11n-falla ds-5780ce9fb5eb 06-central/models
```
`ds-5780ce9fb5eb` supone que ambos pesos salieron del mismo dataset.

## 2. Comprobar que ONNX responde igual que .pt
```bash
exp python 05-mock-service/scripts/check_parity.py 03-models/best.pt 06-central/models/2.0.0/model.onnx examples
exp python 05-mock-service/scripts/check_parity.py 06-central/models/yolo11n.pt 06-central/models/2.1.0/model.onnx examples
```

## 3. Levantar 10 máquinas simuladas
```bash
export FLEET_TOKEN=$(openssl rand -hex 16)
docker compose -f 06-central/compose.yaml up --build -d --scale edge=10
ctl() { docker compose -f 06-central/compose.yaml exec central python ctl.py "$@"; }
ctl production 2.0.0
ctl status      # esperar unos 20 s: 10 máquinas en 2.0.0
ctl canary 2.1.0
ctl status      # solo la canary pasa a 2.1.0
ctl rollback    # o: ctl promote
```
Apagar y borrar el estado: `docker compose -f 06-central/compose.yaml down -v`

## Límites
- Sin compuertas de calidad (fase 2): la candidata se elige a mano.
- Sin telemetría ni rollback automático (fase 4): `rollback` es manual.
- Durante el cambio de modelo, `/predict` responde 503 por un momento. No espera a una pausa entre lotes.
- Las máquinas simuladas no publican puerto; la interfaz sigue en `05-mock-service`.
