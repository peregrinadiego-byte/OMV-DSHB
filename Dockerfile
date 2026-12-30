FROM python:3.12-slim

WORKDIR /app
COPY . /app

ENV PYTHONUNBUFFERED=1 \
    HUB_HOST=0.0.0.0 \
    HUB_PORT=8088 \
    HUB_DB_PATH=/app/data/hub.db

EXPOSE 8088

CMD ["python3", "-m", "backend.hub_server"]
