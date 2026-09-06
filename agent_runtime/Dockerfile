# syntax=docker/dockerfile:1.7
FROM python:3.11-slim AS builder
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /build
COPY backend/pyproject.toml ./
COPY backend/app ./app
RUN python -m pip wheel --wheel-dir /wheels ".[agent,agentcore]"

FROM python:3.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
RUN groupadd --system agentcore && useradd --system --gid agentcore agentcore
WORKDIR /app
COPY --from=builder /wheels /wheels
RUN python -m pip install --no-cache-dir /wheels/* && rm -rf /wheels
COPY --chown=agentcore:agentcore backend/app ./app
COPY --chown=agentcore:agentcore agent_runtime ./agent_runtime
USER agentcore
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ping', timeout=8)"
CMD ["python", "-m", "agent_runtime.main"]
