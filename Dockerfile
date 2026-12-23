# Stage 1: Build React + TypeScript frontend
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Minimal Python 3.12 runtime
FROM python:3.12-slim AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FORGE_HOST=0.0.0.0 \
    FORGE_PORT=8765 \
    FORGE_DATA_DIR=/data

RUN useradd --create-home --shell /bin/bash forgeuser && mkdir -p /data /repos && chown -R forgeuser:forgeuser /data /app

COPY pyproject.toml requirements.txt requirements-dev.txt README.md LICENSE ./
COPY backend/ ./backend/
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements-dev.txt \
    && pip install --no-cache-dir --no-deps .

COPY --from=frontend-builder /app/frontend/dist ./frontend/dist
COPY validation_fixture/ ./validation_fixture/

USER forgeuser
EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health', timeout=3)" || exit 1

CMD ["forge", "serve", "--host", "0.0.0.0", "--port", "8765"]
