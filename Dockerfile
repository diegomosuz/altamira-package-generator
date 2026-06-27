FROM python:3.12-slim

WORKDIR /app

# Instalar dependencias del sistema mínimas
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libxml2-dev libxslt-dev \
    && rm -rf /var/lib/apt/lists/*

# Copiar solo lo necesario para resolver dependencias primero (cache de capas)
# README.md requerido por hatchling para construir la distribución
COPY pyproject.toml README.md ./
COPY src/ src/
COPY config/ config/
COPY templates/ templates/
COPY tests/fixtures/ fixtures/

# Actualizar pip y hatchling para garantizar compatibilidad con pyproject.toml
RUN pip install --no-cache-dir --upgrade pip hatchling

# Instalar la aplicación (sin extras de desarrollo)
RUN pip install --no-cache-dir .

# Directorios de trabajo en tiempo de ejecución
RUN mkdir -p /app/output /app/runs /app/.cache/llm /app/examples

# Crear usuario no-root y ceder propiedad de los directorios mutables
RUN groupadd --gid 1001 appuser \
    && useradd --uid 1001 --gid appuser --shell /bin/bash --create-home appuser \
    && chown -R appuser:appuser /app/output /app/runs /app/.cache /app/examples

USER appuser

# No copiar .env — se inyecta en tiempo de ejecución vía env_file o variables de entorno
ENTRYPOINT ["altamira-gen"]
CMD ["--help"]
