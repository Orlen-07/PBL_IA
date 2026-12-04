#!/usr/bin/env bash
# Uso (desde cualquier carpeta):  sudo bash 06-central/demo.sh prepare | up | down
set -euo pipefail
cd "$(dirname "$0")"
[ -f .env ] || echo "FLEET_TOKEN=$(openssl rand -hex 8)" > .env
case "${1:-}" in
  prepare)  # una vez, con internet, y de nuevo si cambia el código
    docker build -t flota-edge -f - ../05-mock-service <<'DOCKER'
FROM pc10-export
ENV MODEL_PATH=/none LOG_DIR=/data
WORKDIR /srv
COPY app ./app
USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
DOCKER
    docker compose build central ;;
  up)  # empieza siempre con la flota limpia en 2.0.0
    for v in 2.0.0 2.1.0 9.9.9; do
      [ -f "models/$v/metrics.json" ] || { echo "Falta models/$v/metrics.json (ver README)"; exit 1; }
    done
    docker compose down -v
    docker compose up -d --no-build --scale edge=10
    sleep 8
    docker compose exec -T central python ctl.py production 2.0.0
    echo
    echo "Panel:  http://127.0.0.1:9000"
    echo "Clave:  $(cut -d= -f2 .env)" ;;
  down) docker compose down -v ;;
  *) echo "Uso: demo.sh prepare | up | down"; exit 1 ;;
esac
