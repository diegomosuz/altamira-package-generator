# Ejecución con Docker

---

## Construcción de la imagen

```powershell
docker build -t altamira-gen:local .
```

La imagen:
- Base: `python:3.12-slim`
- Usuario no-root: `appuser` (UID/GID 1001)
- Fixtures de blueprints incluidos en `/app/fixtures/`
- Entrypoint: `altamira-gen`
- `.env` **no** se incluye (se inyecta en runtime)

---

## Verificar la imagen

```powershell
docker run --rm altamira-gen:local --help
```

---

## Generar paquete BAJA (fixture, sin LLM)

```powershell
New-Item -ItemType Directory -Force -Path output, runs

docker run --rm `
  -v "${PWD}/output:/app/output" `
  -v "${PWD}/runs:/app/runs" `
  altamira-gen:local `
  generate `
    --complexity BAJA `
    --unit "Prestamos" `
    --blueprint-file /app/fixtures/blueprints/prestamos_baja.json `
    --semantic-fixtures /app/fixtures/semantic/prestamos_baja `
    --seed 123 `
    --output /app/output
```

El ZIP queda en `output/packages/` del host.

---

## Generar con LLM real

Crear el archivo `.env` con las claves y usarlo como `env-file`:

```powershell
docker run --rm `
  --env-file .env `
  -v "${PWD}/output:/app/output" `
  -v "${PWD}/runs:/app/runs" `
  -v "${PWD}/.cache:/app/.cache" `
  altamira-gen:local `
  generate --complexity MEDIA --unit "Tarjetas" --seed 42 --output /app/output
```

---

## Validar un ZIP generado

```powershell
$zip = (Get-ChildItem output\packages -Name | Select-Object -Last 1)

docker run --rm `
  -v "${PWD}/output:/app/output" `
  altamira-gen:local `
  validate "/app/output/packages/$zip"
```

---

## Inspeccionar un ZIP

```powershell
docker run --rm `
  -v "${PWD}/output:/app/output" `
  altamira-gen:local `
  inspect "/app/output/packages/$zip"
```

---

## Smoke tests en Docker

```powershell
docker run --rm `
  -v "${PWD}/output:/app/output" `
  -v "${PWD}/runs:/app/runs" `
  altamira-gen:local `
  smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42 `
    --report-dir /app/runs/smoke-tests
```

El reporte queda en `runs/smoke-tests/<timestamp>/report.json` del host.

---

## Con Docker Compose

El archivo `compose.yaml` define la imagen, volúmenes y env_file:

```powershell
# Construir
docker compose build

# Ver ayuda
docker compose run --rm altamira-gen --help

# Generar (fixture)
docker compose run --rm altamira-gen `
  generate --complexity BAJA --unit "Prestamos" `
  --blueprint-file /app/fixtures/blueprints/prestamos_baja.json `
  --semantic-fixtures /app/fixtures/semantic/prestamos_baja `
  --seed 123

# Smoke tests
docker compose run --rm altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA
```

---

## Volúmenes

| Ruta del host | Ruta en contenedor | Propósito |
|---|---|---|
| `./output` | `/app/output` | ZIPs generados y workspaces |
| `./runs` | `/app/runs` | Metadatos de ejecuciones |
| `./.cache` | `/app/.cache` | Caché LLM local |
| `./tests/fixtures` | `/app/fixtures` (ro) | Fixtures de blueprints |

---

## Variables de entorno en Docker

Pasar con `--env-file .env` o con `-e VARIABLE=valor`:

```powershell
docker run --rm `
  -e LLM_PROVIDER=openai `
  -e OPENAI_API_KEY=sk-... `
  -e OPENAI_MODEL=gpt-4o `
  altamira-gen:local `
  providers
```

---

## Troubleshooting Docker Desktop

### `docker: command not found`
Docker Desktop no está instalado o el PATH no está configurado.
Instalar Docker Desktop y reiniciar la terminal.

### `permission denied` al escribir en volúmenes

El usuario `appuser` (UID 1001) no tiene permiso sobre el directorio del host.

```powershell
# Crear los directorios antes de montar
New-Item -ItemType Directory -Force -Path output, runs
```

### El contenedor no encuentra los fixtures

Los fixtures están embebidos en la imagen en `/app/fixtures/`. Verificar que se usa la imagen
correcta (no una imagen anterior sin los fixtures):

```powershell
docker build --no-cache -t altamira-gen:local .
```

### `altamira-gen: not found` dentro del contenedor

La instalación de la imagen falló. Reconstruir:

```powershell
docker build --no-cache -t altamira-gen:local .
docker run --rm altamira-gen:local --version
```
