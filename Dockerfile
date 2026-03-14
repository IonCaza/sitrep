FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md .
RUN pip install --no-cache-dir .

COPY src/ src/
COPY alembic.ini .
COPY alembic/ alembic/

ENV PYTHONPATH=/app/src
