FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY apps/web/package*.json ./
RUN npm ci
COPY apps/web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /studio
ENV PYTHONPATH=/studio/packages PYTHONDONTWRITEBYTECODE=1 AUDIT_DB=/state/studio.sqlite
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && useradd -m -u 10001 studio && mkdir -m 700 /state && chown studio /state
COPY packages/ packages/
COPY apps/api/ apps/api/
COPY apps/__init__.py apps/access.py apps/
COPY sample_data/ sample_data/
COPY --from=web /web/dist apps/web/dist
USER studio
EXPOSE 8111
CMD ["python","-m","uvicorn","apps.api.main:app","--no-proxy-headers","--host","0.0.0.0","--port","8111"]

