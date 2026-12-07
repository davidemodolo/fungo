FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.9 /uv /usr/local/bin/uv
WORKDIR /app
COPY connectors/pyproject.toml connectors/uv.lock ./
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_COMPILE_BYTECODE=1
RUN uv sync --frozen --no-dev --no-install-project
COPY connectors/fungo_mcp ./fungo_mcp
COPY fixtures/data /fixtures/data
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONPATH=/app
RUN useradd -r -u 10001 mcp && mkdir -p /data && chown mcp /data
USER mcp
EXPOSE 8000
# The module to run is set per service: python -m fungo_mcp.<name>
CMD ["python", "-m", "fungo_mcp.fake_mail"]
