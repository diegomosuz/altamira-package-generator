# Troubleshooting

---

## La aplicación no encuentra fixtures

**Síntoma:**
```
Phase5Error: Directorio de fixtures no encontrado: tests/fixtures/semantic/prestamos_baja
```

**Causa:** La ruta pasada a `--semantic-fixtures` no existe o es relativa a un directorio diferente.

**Solución:**
```powershell
# Verificar que los fixtures existen
Test-Path tests/fixtures/semantic/prestamos_baja  # debe devolver True

# Usar ruta absoluta
$root = (Get-Location).Path
altamira-gen generate `
  --blueprint-file "$root\tests\fixtures\blueprints\prestamos_baja.json" `
  --semantic-fixtures "$root\tests\fixtures\semantic\prestamos_baja" `
  --complexity BAJA --unit "Prestamos" --seed 123
```

En Docker, los fixtures están en `/app/fixtures/`:
```powershell
docker run ... altamira-gen generate `
  --blueprint-file /app/fixtures/blueprints/prestamos_baja.json `
  --semantic-fixtures /app/fixtures/semantic/prestamos_baja ...
```

---

## `validate` falla con `PROFILE_VALID: false`

**Síntoma:**
```
[altamira-gen] PROFILE_VALID: false
  total_programas=2 fuera de rango [3, 6] para perfil BAJA
```

**Causas posibles:**
1. El paquete fue generado con un fixture incorrecto (menos programas de lo esperado).
2. El perfil del manifest no coincide con la complejidad del fixture.
3. El validador usa una versión desactualizada de `complexity_profiles.yaml`.

**Solución:**
```powershell
# Ver qué perfil declara el manifest
altamira-gen inspect "output\packages\PAQ_...zip"

# Verificar los rangos actuales del perfil
python -c "
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.domain.models import ComplexityLevel
r = ComplexityProfileRepository()
p = r.get(ComplexityLevel.BAJA)
print('programs_total:', p.programs_total.min, '-', p.programs_total.max)
"
```

---

## Matriz original FAIL

**Síntoma en el chequeo independiente:**
```
MATRIZ ORIGINAL: FAIL
 - ALTA: programas=16 fuera de [20,40]
```

**Causa:** El fixture de ALTA tiene menos programas de los que exige la matriz oficial.

**Solución:** Revisar el blueprint fixture correspondiente y asegurar que las cantidades
caen dentro de los rangos de `config/complexity_profiles.yaml`. Ver
[COMPLEXITY_MATRIX.md](COMPLEXITY_MATRIX.md).

---

## ZIP sin SHA-256

**Síntoma:** El `result.json` no contiene `zip_sha256` o el valor es vacío.

**Causa:** El empaquetado se interrumpió o hubo errores de validación que impidieron el ZIP.

**Solución:**
```powershell
# Verificar que la generación terminó sin errores
Get-Content runs\<run_id>\result.json | Select-String "zip_sha256"

# Si el campo está vacío, regenerar el paquete
altamira-gen generate ... --seed 123
```

---

## Error de provider LLM

### `LLMConfigError: OPENAI_API_KEY no está configurada`

```powershell
# Verificar que .env contiene la clave
Get-Content .env | Select-String "OPENAI_API_KEY"

# Usar modo fixture si no se tiene clave
altamira-gen generate --blueprint-file ... --semantic-fixtures ...
```

### `LLMHTTPError: Petición inválida a OpenAI (HTTP 400): Invalid schema for response_format`

**Causa:** El schema JSON enviado a OpenAI no cumple el modo estricto (`strict: true`).
Esto puede ocurrir con versiones anteriores del paquete que usaban `dict[str, str]`
directamente en modelos Pydantic.

**Solución:** Actualizar a la versión actual. El `OpenAIProvider` ahora usa
`normalize_openai_strict_schema()` que garantiza compatibilidad con Structured Outputs.

### `LLMHTTPError: Rate limit de OpenAI (HTTP 429)`

El modelo está saturado. El sistema reintenta automáticamente hasta `LLM_MAX_RETRIES` veces
con backoff. Si persiste, aumentar `LLM_TIMEOUT_SECONDS` o reducir la frecuencia de llamadas.

### `LLMTimeoutError` durante la generación

La llamada al LLM superó el timeout configurado.

```powershell
# Aumentar el timeout en .env
LLM_TIMEOUT_SECONDS=300
LLM_MAX_RETRIES=5
```

Para perfiles ALTA o MUY_ALTA, el planificador puede tardar más de 2 minutos en responder.
El valor por defecto (120s) es adecuado para BAJA y MEDIA.

### `LLMConnectionError: Error de conexión con el gateway PwC`

Verificar que `PWC_GENAI_BASE_URL` es accesible desde la red actual y que la clave es válida.

---

## `generate` termina en "Blueprint preparado" sin crear ZIP

**Síntoma:**

```
[altamira-gen] Blueprint preparado — run_id=<uuid>
[altamira-gen] Sistemas: 1
...
(sin más salida; exit 0)
```

**Causa:** Versión anterior del paquete con un bug donde toda la pipeline (Fases 5-8)
estaba condicionada a `--semantic-fixtures`. Con `--provider openai` sin fixtures, el
comando terminaba tras el blueprint.

**Solución:** Actualizar a la versión actual. La pipeline (render → métricas → validación →
empaquetado) ahora siempre se ejecuta después del blueprint, independientemente de si se
pasan `--semantic-fixtures` o no.

---

## `output/packages/` vacío tras una generación

**Síntoma:** El comando `generate` termina con exit code 1 y el directorio `output/packages/`
está vacío.

**Causa más probable:** La Fase 7 (validación) detectó errores que impidieron el empaquetado.

**Diagnóstico:**

```powershell
# Ver el último run_id en el log de salida o en ./runs/
$run = (Get-ChildItem runs\ | Sort-Object LastWriteTime | Select-Object -Last 1).Name
Get-Content "runs\$run\validation-report.json" | ConvertFrom-Json |
    Select-Object -ExpandProperty issues |
    Where-Object { $_.severity -eq "ERROR" }
```

Cada issue incluye `code`, `message`, `file` y `suggestion`. Corregir los ERRORs y regenerar.
Si el error persiste tras 3 ciclos de reparación, ver la sección de reparación en
[OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md).

---

## Error Docker

### `docker: error during connect`

Docker Desktop no está en ejecución.

```powershell
# Iniciar Docker Desktop y esperar 30 segundos
Start-Process "Docker Desktop"
Start-Sleep 30
docker ps
```

### `permission denied` al escribir en volumen montado

```powershell
# Asegurarse de que los directorios existen en el host
New-Item -ItemType Directory -Force -Path output, runs
# Verificar que no hay bloqueo por antivirus o políticas
```

### La imagen no contiene los fixtures

Reconstruir la imagen después de actualizar fixtures:

```powershell
docker build --no-cache -t altamira-gen:local .
```

---

## Problemas de encoding en Windows

### Caracteres especiales en nombres de unidades

```powershell
# Asegurar UTF-8 en la sesión
$env:PYTHONUTF8 = "1"
chcp 65001

altamira-gen generate --unit "Préstamos" --complexity BAJA
```

### Archivo .env con BOM

Si `.env` fue guardado con BOM (UTF-8 BOM), las variables pueden no cargarse correctamente.
Guardarlo como UTF-8 sin BOM desde el editor de texto.

---

## Rutas Windows vs. Linux

El proyecto usa `pathlib.Path` internamente, que es compatible con ambas plataformas. Sin
embargo, en los comandos CLI se deben usar separadores del sistema:

```powershell
# Windows
altamira-gen validate output\packages\PAQ_...zip

# Linux/macOS
altamira-gen validate output/packages/PAQ_...zip

# Ruta absoluta (recomendada en scripts)
altamira-gen validate (Resolve-Path output\packages\PAQ_...zip)
```

---

## `pytest` falla: `ImportError: cannot import name '...'`

El entorno virtual no está activado o la instalación editable está desactualizada.

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m pytest --collect-only -q | Select-Object -Last 3
```

---

## `smoke-test` produce `REDUCED_ONLY` en lugar de `PASS`

**Causa:** La pipeline completa (Fases 5-8) no pudo completarse para ese perfil, posiblemente
por un fixture incompatible o un error en los renderers.

**Diagnóstico:**
```powershell
# Ver el detalle del reporte
$report = Get-Content runs\smoke-tests\<timestamp>\report.json | ConvertFrom-Json
$report.results | Where-Object { $_.status -ne "PASS" } | Select-Object profile, status, fail_reasons
```
