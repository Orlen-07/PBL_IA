# Flota y despliegue canario (demo, estación PC10)

Todos los comandos se ejecutan desde la raíz del repo (Linux).

## 1. Exportar los modelos a ONNX (una vez)
Descomprime `results.zip` fuera del repo y ubica `modelo_yolo11n.pt`.

```bash
DS=$(python3 05-mock-service/scripts/data_version.py /ruta/dataset_montaje)   # versión de datos por contenido
docker build -t pc10-export -f 05-mock-service/Dockerfile.export 05-mock-service
alias exp='docker run --rm --user $(id -u):$(id -g) -v "$PWD":/repo pc10-export'
exp python 05-mock-service/scripts/export_onnx.py 03-models/best.pt 2.0.0 yolov8n-falla "$DS" 06-central/models
cp /ruta/a/modelo_yolo11n.pt 06-central/models/yolo11n.pt
exp python 05-mock-service/scripts/export_onnx.py 06-central/models/yolo11n.pt 2.1.0 yolo11n-falla "$DS" 06-central/models
```
`$DS` supone que ambos pesos salieron del mismo dataset (`dataset_montaje`).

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

## 4. Compuerta de calidad
Descomprime el export de Label Studio **fuera del repo** (`images/`, `labels/`, `classes.txt`) y mide cada paquete:
```bash
for v in 2.0.0 2.1.0; do
  sudo docker run --rm --user $(id -u):$(id -g) -v "$PWD":/repo -v "/ruta/golden":/golden:ro pc10-export \
    python 06-central/evaluate_package.py 06-central/models/$v /golden
done
```
`canary V` se rechaza si la candidata baja el recall, supera las falsas alarmas (`fpr` > máx(0.20, las de producción)) o excede `MAX_P95_MS` (1000) o `MAX_MEM_MB` (1024).

Si cambia el postproceso (por ejemplo el filtro de partes), vuelve a ejecutar `evaluate_package.py` en cada paquete: un `metrics.json` anterior no incluye `fpr` o se midió con otro postproceso, y la compuerta lo rechaza o lo compara mal.

## 5. Telemetría y rollback automático
`python3 06-central/make_faulty.py` crea la versión 9.9.9, defectuosa a propósito. Con la flota en 2.0.0:
`ctl canary 9.9.9` (la compuerta la rechaza), `ctl canary 9.9.9 force`, esperar 15 s y enviar piezas con
`docker compose -f 06-central/compose.yaml exec central python simulate.py`, luego `ctl status`.

## Límites
- El conjunto de la compuerta no es independiente si sus fotos se usaron para entrenar: las cifras salen infladas.
- La latencia y la memoria se miden en esta computadora, no en el hardware de planta.
- La telemetría cubre tasa de rechazo, confianza y tiempo de inferencia; no temperatura ni falsos rechazos confirmados.
- El rollback compara con umbrales fijos y 30 piezas mínimas por grupo; no es una prueba estadística.
- El aviso del rollback queda en `ctl status` y en el log del servidor; no envía mensajes.
- Con el simulador las fotos son las de `examples/`: demuestra el mecanismo, no el desempeño.
- Durante el cambio de modelo, `/predict` responde 503 por un momento.

## Panel gráfico (puerto 9000)
`sudo bash 06-central/demo.sh prepare` (una vez), `sudo bash 06-central/demo.sh up` y abrir `http://127.0.0.1:9000`
con la clave que imprime. Apagar: `sudo bash 06-central/demo.sh down`.
