FROM node:24-bookworm-slim AS widget
WORKDIR /widget
COPY apps/chatgpt/package*.json ./
RUN npm ci
COPY apps/chatgpt/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /studio
ENV PYTHONPATH=/studio/packages PYTHONDONTWRITEBYTECODE=1 MCP_BIND=0.0.0.0
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && useradd -m -u 10001 studio
COPY packages/ packages/
COPY apps/chatgpt/ apps/chatgpt/
COPY apps/__init__.py apps/access.py apps/
COPY --from=widget /widget/dist apps/chatgpt/dist
USER studio
EXPOSE 8112
CMD ["python","-m","apps.chatgpt.server"]

