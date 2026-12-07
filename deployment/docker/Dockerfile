# Optional server/lab deployment (the desktop install never needs Docker).
FROM node:22-bookworm-slim AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 JMI_HOME=/var/lib/jmi DJANGO_SETTINGS_MODULE=backend.config.settings.prod
WORKDIR /app
COPY pyproject.toml README.md ./
COPY jmi_shared jmi_shared
COPY backend backend
COPY ai_engine ai_engine
COPY data_import data_import
COPY scraping scraping
COPY database database
RUN pip install --no-cache-dir ".[postgres]" \
 && pip install --no-cache-dir https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
COPY --from=frontend /src/frontend/dist /app/frontend/dist
COPY deployment/docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh && useradd -m jmi && mkdir -p /var/lib/jmi && chown -R jmi /var/lib/jmi
USER jmi
EXPOSE 8740
ENTRYPOINT ["/entrypoint.sh"]
CMD ["web"]
