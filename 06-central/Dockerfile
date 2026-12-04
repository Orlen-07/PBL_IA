FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1
WORKDIR /srv
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY fleet.py server.py ctl.py ./
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "9000"]
