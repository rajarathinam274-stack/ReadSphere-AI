# One container for a small private test: the API, with the built frontend beside it.
# Build from the repository root: docker build -f infrastructure/gcp/Dockerfile .
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    WEB_ROOT=/site
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=web /web/dist /site

# The bucket of book files is mounted for this user by number, in readsphere.sh.
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home app
USER app

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
