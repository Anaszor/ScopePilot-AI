FROM python:3.12-slim

WORKDIR /workspace

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/workspace:/workspace/backend

RUN apt-get update && apt-get install -y --no-install-recommends curl build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY backend/pyproject.toml /workspace/backend/pyproject.toml
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir \
        fastapi uvicorn[standard] pydantic pydantic-settings \
        sqlalchemy[asyncio] asyncpg aiosqlite httpx qdrant-client mcp numpy python-dotenv

COPY backend/app /workspace/backend/app
COPY mcp_server /workspace/mcp_server

EXPOSE 8001

HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
    CMD curl -fsS http://localhost:8001/health || exit 1

CMD ["python", "mcp_server/server.py", "--transport", "http", "--host", "0.0.0.0", "--port", "8001"]
