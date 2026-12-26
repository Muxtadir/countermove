FROM node:22-alpine AS ui
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
COPY user-study/tasks.json /app/user-study/tasks.json
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ENVIRONMENT=production DEBUG=false CODEX_ENABLED=false COUNTERMOVE_DB=/tmp/countermove.sqlite3
WORKDIR /app
COPY user-study/tasks.json /app/user-study/tasks.json
COPY engine/pyproject.toml ./engine/
COPY engine/countermove ./engine/countermove
RUN pip install --no-cache-dir './engine[api]' && useradd --system --no-create-home manager
COPY --from=ui /app/web/dist ./web/dist
WORKDIR /app/engine
USER manager
CMD ["sh","-c","exec python -m uvicorn countermove.api:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --no-proxy-headers --no-access-log --log-level warning"]
