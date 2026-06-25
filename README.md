# altamira-gen

Generador sintético de paquetes Altamira para core bancario IBM z/OS.

Produce paquetes `.zip` con artefactos COBOL, JCL, DDL, BMS, XML y CSV coherentes para una unidad funcional bancaria, con cuatro niveles de complejidad: `BAJA`, `MEDIA`, `ALTA` y `MUY_ALTA`.

> Estado actual: **Fase 1 — Esqueleto del proyecto**. Los comandos son operativos como stubs; la lógica de generación se implementa en fases posteriores.

---

## Requisitos

- Python ≥ 3.12 (probado con 3.13)
- Docker Desktop (para ejecución en contenedor)

---

## Instalación local

```bash
# Crear y activar entorno virtual
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# Linux / macOS
source .venv/bin/activate

# Instalar con dependencias de desarrollo
pip install -e ".[dev]"
```

---

## Configuración

Copiar `.env.example` a `.env` y completar las variables:

```bash
cp .env.example .env
```

Variables disponibles:

| Variable | Descripción | Por defecto |
|---|---|---|
| `LLM_PROVIDER` | `openai` o `pwc_gateway` | `openai` |
| `OPENAI_API_KEY` | Clave de la API de OpenAI | — |
| `OPENAI_MODEL` | Modelo de OpenAI a utilizar | `gpt-4o` |
| `PWC_GENAI_API_KEY` | Clave del gateway PwC | — |
| `PWC_GENAI_BASE_URL` | URL base del gateway PwC | — |
| `PWC_GENAI_MODEL` | Modelo en el gateway PwC | `openai.gpt-4o-2024-11-20` |
| `LLM_TIMEOUT_SECONDS` | Timeout de llamadas LLM | `120` |
| `LLM_MAX_RETRIES` | Reintentos en errores transitorios | `3` |
| `ALTAMIRA_GEN_OUTPUT_DIR` | Directorio de salida ZIP | `./output` |
| `ALTAMIRA_GEN_RUNS_DIR` | Directorio de ejecuciones | `./runs` |
| `ALTAMIRA_GEN_CACHE_DIR` | Caché LLM local | `./.cache/llm` |

**Nunca commitear `.env`**. Está incluido en `.gitignore`.

---

## Comandos

### `generate` — Generar un paquete

```bash
altamira-gen generate \
  --complexity MEDIA \
  --unit "Préstamos" \
  --provider openai \
  --seed 12345 \
  --output ./output
```

Opciones:

| Opción | Descripción |
|---|---|
| `--complexity` | `BAJA`, `MEDIA`, `ALTA` o `MUY_ALTA` (requerido) |
| `--unit` | Nombre de la unidad funcional (requerido) |
| `--provider` | `openai` o `pwc_gateway` |
| `--seed` | Semilla para reproducibilidad |
| `--output` | Directorio de salida |
| `--module-code` | Código de módulo de 3 caracteres (A-Z0-9) |
| `--blueprint-file` | Blueprint JSON previo (omite la fase LLM) |

### `validate` — Validar un paquete

```bash
altamira-gen validate ./output/PAQ_PRE_MEDIA_12345.zip
```

### `inspect` — Inspeccionar un paquete

```bash
altamira-gen inspect ./output/PAQ_PRE_MEDIA_12345.zip
```

### `providers` — Ver proveedores configurados

```bash
altamira-gen providers
```

Muestra el proveedor activo y el estado de las claves (sin exponer valores).

---

## Ejecución con Docker

```bash
# Construir imagen
docker compose build

# Ver ayuda
docker compose run --rm altamira-gen --help

# Generar paquete
docker compose run --rm altamira-gen \
  generate --complexity MEDIA --unit "Préstamos" --seed 42

# Los resultados quedan en ./output y ./runs del host
```

---

## Desarrollo

```bash
# Lint
ruff check .

# Type checking
mypy src

# Pruebas
pytest

# Todo junto
ruff check . && mypy src && pytest
```

---

## Estructura del repositorio

```
.
├── CLAUDE.md                    # Instrucciones para Claude Code
├── ARCHITECTURE.md              # Decisiones de arquitectura
├── pyproject.toml               # Configuración del proyecto
├── Dockerfile
├── compose.yaml
├── .env.example                 # Plantilla de variables de entorno
├── config/                      # Catálogos YAML (Fase 3)
├── prompts/                     # Prompts LLM versionados (Fase 4)
├── templates/                   # Plantillas Jinja2 (Fase 5)
├── schemas/
│   └── package_blueprint.schema.json
├── src/altamira_gen/
│   ├── cli.py                   # Comandos CLI
│   ├── config.py                # Configuración desde env
│   └── domain/
│       └── models.py            # Modelos Pydantic
└── tests/
    └── unit/
        ├── test_cli.py
        └── test_config.py
```
