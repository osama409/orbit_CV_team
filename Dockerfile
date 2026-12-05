# Stage 1: Build React + Vite Frontend
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY hub/frontend/package*.json ./
RUN npm ci || npm install
COPY hub/frontend/ ./
RUN npm run build

# Stage 2: FastAPI + Built SPA (Hugging Face Spaces runs on port 7860 as UID 1000)
FROM python:3.12-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY hub/__init__.py ./hub/__init__.py
COPY hub/backend ./hub/backend
COPY --from=frontend-builder /build/frontend/dist ./hub/frontend/dist

# Ensure non-root UID 1000 (Hugging Face Spaces default) can write fallback SQLite/logs if needed
RUN mkdir -p /app/hub/data && chmod -R 777 /app/hub/data

EXPOSE 7860 10000

CMD ["sh", "-c", "uvicorn hub.backend.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
