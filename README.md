# altamira-gen

Generador sintético de paquetes Altamira para core bancario IBM z/OS.

Produce paquetes `.zip` con artefactos COBOL, JCL, DDL, BMS, XML y CSV coherentes para una unidad funcional bancaria, con cuatro niveles de complejidad: `BAJA`, `MEDIA`, `ALTA` y `MUY_ALTA`.

> Estado actual: **Fase 9 — Docker Desktop y smoke tests de los cuatro perfiles completados.**

---

## Requisitos

- Python ≥ 3.12 (probado con 3.13)
- Docker Desktop (para ejecución en contenedor)

---

## Instalación local

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

```bash
# Linux / macOS
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

---

## Configuración

Copiar `.env.example` a `.env` y completar las variables:

```powershell
Copy-Item .env.example .env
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
| `--semantic-fixtures` | Directorio con modelos semánticos JSON (omite LLM) |

**Generación sin LLM (fixture-based):**

```bash
altamira-gen generate \
  --complexity BAJA \
  --unit "Préstamos" \
  --blueprint-file tests/fixtures/blueprints/prestamos_baja.json \
  --semantic-fixtures tests/fixtures/semantic/prestamos_baja \
  --seed 123 \
  --output ./output
```

### `validate` — Validar un paquete

```bash
altamira-gen validate ./output/packages/PAQ_ICBC_AR_PRESTAMOS_BAJA_20260626_123456.zip
```

### `inspect` — Inspeccionar un paquete

```bash
altamira-gen inspect ./output/packages/PAQ_ICBC_AR_PRESTAMOS_BAJA_20260626_123456.zip
```

### `smoke-test` — Smoke tests de los cuatro perfiles

```bash
# Todos los perfiles (BAJA y MEDIA con packaging, ALTA y MUY_ALTA reducido)
altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42

# Solo perfiles con LLM fixture
altamira-gen smoke-test --profiles BAJA,MEDIA --seed 123

# Directorio de reporte personalizado
altamira-gen smoke-test --report-dir ./runs/smoke-tests
```

El reporte se escribe en `--report-dir/<timestamp>/report.json`.

### `providers` — Ver proveedores configurados

```bash
altamira-gen providers
```

Muestra el proveedor activo y el estado de las claves (sin exponer valores).

---

## Ejecución con Docker Desktop

### Construir la imagen

```powershell
docker build -t altamira-gen:local .
```

### Ver ayuda

```powershell
docker run --rm altamira-gen:local --help
```

### Generar paquete BAJA sin LLM (fixture-based)

```powershell
# Crear directorios de salida si no existen
New-Item -ItemType Directory -Force -Path output, runs

docker run --rm `
  -v "${PWD}/output:/app/output" `
  -v "${PWD}/runs:/app/runs" `
  -v "${PWD}/tests/fixtures:/app/fixtures:ro" `
  altamira-gen:local `
  generate `
    --complexity BAJA `
    --unit "Prestamos" `
    --blueprint-file /app/fixtures/blueprints/prestamos_baja.json `
    --semantic-fixtures /app/fixtures/semantic/prestamos_baja `
    --seed 123 `
    --output /app/output
```

### Validar el ZIP generado

```powershell
$zip = (Get-ChildItem output\packages -Name | Select-Object -Last 1)
docker run --rm `
  -v "${PWD}/output:/app/output" `
  altamira-gen:local `
  validate "/app/output/packages/$zip"
```

### Inspeccionar el ZIP

```powershell
docker run --rm `
  -v "${PWD}/output:/app/output" `
  altamira-gen:local `
  inspect "/app/output/packages/$zip"
```

### Smoke tests en Docker

```powershell
docker run --rm `
  -v "${PWD}/output:/app/output" `
  -v "${PWD}/runs:/app/runs" `
  -v "${PWD}/tests/fixtures:/app/fixtures:ro" `
  altamira-gen:local `
  smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42 `
    --report-dir /app/runs/smoke-tests
```

### Usando docker compose

```powershell
# Construir
docker compose build

# Ver ayuda
docker compose run --rm altamira-gen --help

# Generar paquete
docker compose run --rm altamira-gen `
  generate --complexity BAJA --unit "Prestamos" `
  --blueprint-file /app/fixtures/blueprints/prestamos_baja.json `
  --semantic-fixtures /app/fixtures/semantic/prestamos_baja `
  --seed 123

# Smoke tests
docker compose run --rm altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA
```

---

## Generar con proveedor LLM real

```bash
# Con OpenAI
altamira-gen generate \
  --complexity MEDIA \
  --unit "Cuentas" \
  --provider openai \
  --seed 42

# Con gateway PwC
altamira-gen generate \
  --complexity ALTA \
  --unit "Tarjetas" \
  --provider pwc_gateway \
  --seed 42
```

En Docker con credenciales:

```powershell
# Copiar .env.example a .env y configurar claves
Copy-Item .env.example .env
# Editar .env con las claves reales

docker compose run --rm altamira-gen `
  generate --complexity MEDIA --unit "Cuentas" --seed 42
```

---

## Desarrollo

```powershell
# Lint (Windows PowerShell)
.venv\Scripts\ruff check .

# Type checking
.venv\Scripts\mypy src

# Pruebas rápidas (excluye smoke tests lentos)
python -m pytest -m "not slow and not docker" -q

# Suite completa (incluye smoke tests lentos)
python -m pytest -q

# Todo junto
.venv\Scripts\ruff check . ; .venv\Scripts\mypy src ; python -m pytest -q
```

---

## Estructura del repositorio

```
.
├── CLAUDE.md                    # Instrucciones para Claude Code
├── ARCHITECTURE.md              # Decisiones de arquitectura
├── SPEC_DECISIONS.md            # Decisiones de especificación
├── pyproject.toml               # Configuración del proyecto
├── Dockerfile                   # Imagen Docker non-root
├── compose.yaml                 # Compose con volúmenes y env_file
├── .dockerignore                # Exclusiones de la imagen
├── .env.example                 # Plantilla de variables de entorno
├── config/                      # Catálogos YAML
│   ├── complexity_profiles.yaml
│   ├── unit_modules.yaml
│   ├── regulations_catalog.yaml
│   └── external_programs.yaml
├── prompts/                     # Prompts LLM versionados
├── templates/                   # Plantillas Jinja2
├── src/altamira_gen/
│   ├── cli.py                   # Comandos CLI
│   ├── config.py                # Configuración desde env
│   ├── domain/                  # Modelos Pydantic
│   ├── llm/                     # Proveedores LLM
│   ├── planning/                # Planner, allocators, catálogos
│   ├── registry/                # ArtifactRegistry
│   ├── generation/              # Fase 5: render de artefactos
│   ├── expansion/               # Fase 6: expansión LOC/ciclo/acoplamiento
│   ├── metrics/                 # Fase 6: cálculo de métricas
│   ├── validation/              # Fase 7: validadores (14)
│   ├── repair/                  # Fase 7: reparación determinística
│   ├── packaging/               # Fase 8: ZIP + manifest + SHA-256
│   └── smoke/                   # Smoke tests sin LLM
└── tests/
    ├── fixtures/
    │   ├── blueprints/          # BAJA, MEDIA, ALTA, MUY_ALTA
    │   └── semantic/            # Modelos semánticos BAJA, MEDIA
    ├── unit/
    └── integration/
```
