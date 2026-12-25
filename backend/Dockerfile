# GUMMY OS backend — production image.
# Uses uv for fast, reproducible installs. Runtime deps only (no dev group).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# Bring in the uv binary.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Project metadata first for better layer caching; README is referenced by
# pyproject (readme = "README.md") so it must be present during the build.
COPY pyproject.toml uv.lock README.md alembic.ini ./
COPY app ./app

# The lock file pins every version, so a rebuild cannot pull something untested.
RUN uv sync --no-dev --frozen

# The base image ships no bytecode, and PYTHONDONTWRITEBYTECODE stops Python from
# saving any, so without this every start compiles the standard library and the
# app again. On a small server that is most of the wait.
RUN python -m compileall -q /usr/local/lib/python3.12 app; true

EXPOSE 8000

CMD ["uv", "run", "--no-sync", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
