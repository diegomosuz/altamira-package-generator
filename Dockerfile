FROM python:3.12-slim

WORKDIR /app

# Instalar dependencias del sistema mínimas
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libxml2-dev libxslt-dev \
    && rm -rf /var/lib/apt/lists/*

# Copiar solo lo necesario para resolver dependencias primero (cache de capas)
COPY pyproject.toml ./
COPY src/ src/

# Instalar la aplicación (sin extras de desarrollo)
RUN pip install --no-cache-dir -e .

# Directorios de trabajo en tiempo de ejecución
RUN mkdir -p /app/output /app/runs /app/.cache/llm

# No copiar .env — se inyecta en tiempo de ejecución vía env_file o variables de entorno
ENTRYPOINT ["altamira-gen"]
CMD ["--help"]
