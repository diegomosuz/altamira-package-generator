# Comandos CLI

```
altamira-gen <COMANDO> [OPCIONES]
```

---

## `generate` — Generar un paquete

**Propósito:** ejecuta la pipeline completa (planificación → render → métricas → validación →
empaquetado) y produce un ZIP firmado.

### Parámetros

| Opción | Requerido | Descripción |
|---|---|---|
| `--complexity`, `-c` | Sí | `BAJA`, `MEDIA`, `ALTA` o `MUY_ALTA` |
| `--unit`, `-u` | Sí | Nombre de la unidad funcional (ej. `"Préstamos"`) |
| `--provider` | No | `openai` (por defecto) o `pwc_gateway` |
| `--seed` | No | Entero para reproducibilidad. Se genera aleatoriamente si se omite |
| `--output`, `-o` | No | Directorio base de salida (por defecto `./output`) |
| `--module-code` | No | Código de módulo 3 chars A-Z0-9. Se deriva de la unidad si se omite |
| `--blueprint-file` | No | Blueprint JSON previo; omite la llamada al LLM |
| `--semantic-fixtures` | No | Directorio con fixtures JSON; omite la llamada al LLM para semántica |

### Modo sin LLM (fixture-based)

Cuando se proporcionan `--blueprint-file` y `--semantic-fixtures`, la generación es
completamente determinística — no se realiza ninguna llamada a proveedores LLM.

```powershell
altamira-gen generate `
  --complexity BAJA `
  --unit "Prestamos" `
  --blueprint-file tests/fixtures/blueprints/prestamos_baja.json `
  --semantic-fixtures tests/fixtures/semantic/prestamos_baja `
  --seed 123 `
  --output ./output
```

### Modo con LLM real

```powershell
altamira-gen generate `
  --complexity MEDIA `
  --unit "Tarjetas" `
  --provider openai `
  --seed 42 `
  --output ./output
```

Requiere `OPENAI_API_KEY` configurada en `.env`.

### Salida esperada

```
[altamira-gen] Generación iniciada — unidad='Prestamos', complejidad=BAJA, proveedor=openai, seed=123
[altamira-gen] Blueprint preparado — run_id=<uuid>
[altamira-gen] Sistemas: 1
[altamira-gen] Programas: 3
[altamira-gen] Reglas: 8
[altamira-gen] Registry construido
[altamira-gen] Artefactos renderizados (42 total)
[altamira-gen] Métricas finales: LOC=8507, ciclomática-mediana=6.0, acoplamiento=45
[altamira-gen] Validación: OK (0 errores, 2 warnings, ciclos=0)
[altamira-gen] ZIP: output\packages\PAQ_ICBC_AR_PRESTAMOS_BAJA_20260627_120000.zip
[altamira-gen] SHA-256: <hash>
[altamira-gen] Generación completada
[altamira-gen] result.json: runs\<run_id>\result.json
```

### Errores comunes

- **`Phase5Error`**: el directorio de semantic-fixtures no existe o un archivo JSON es inválido.
- **`LLMConfigError`**: la clave API no está configurada. Verificar con `altamira-gen providers`.
- **Validación con errores**: el ZIP no se genera. Ver el `validation-report.json` en `runs/<run_id>/`.
- **Salida que termina en "Blueprint preparado" sin crear ZIP**: indica un error interno o
  una versión obsoleta. En la versión actual la pipeline (render → métricas → validación →
  empaquetado) siempre continúa después del blueprint. Si el comando termina con exit 0
  sin ZIP, revisar que la instalación está actualizada (`pip install -e ".[dev]"`).

---

## `validate` — Validar un paquete

**Propósito:** verifica la integridad estructural y el cumplimiento del perfil de un ZIP.

### Parámetros

| Argumento/Opción | Descripción |
|---|---|
| `<package>` | Ruta al archivo `.zip` o directorio workspace |
| `--blueprint-file` | Blueprint JSON (requerido para validación cruzada en workspace) |

### Validación de ZIP

```powershell
altamira-gen validate output\packages\PAQ_ICBC_AR_PRESTAMOS_BAJA_20260627_120000.zip
```

Salida en caso de éxito (exit 0):

```
[altamira-gen] STRUCTURAL_VALID: true
[altamira-gen] PROFILE_VALID:    true
[altamira-gen] ZIP válido — estructura y perfil correctos
```

Salida en caso de fallo (exit 1):

```
[altamira-gen] STRUCTURAL_VALID: true
[altamira-gen] PROFILE_VALID:    false
  total_programas=2 fuera de rango [3, 6] para perfil BAJA
[altamira-gen] ZIP estructuralmente válido pero métricas fuera de perfil
```

### Significado de los flags

| Flag | Qué verifica |
|---|---|
| `STRUCTURAL_VALID` | ZIP íntegro, `manifest.xml` presente y XML válido, sin path traversal |
| `PROFILE_VALID` | LOC total, total_programas, total_copybooks, total_tablas, ciclomática mediana y clasificación coherentes con el perfil del manifest |

---

## `inspect` — Inspeccionar un paquete

**Propósito:** muestra metadatos y listado de archivos del ZIP sin extraerlo.

```powershell
altamira-gen inspect output\packages\PAQ_ICBC_AR_PRESTAMOS_BAJA_20260627_120000.zip
```

Salida esperada:

```
[altamira-gen] Inspeccionando: output\packages\PAQ_ICBC_AR_PRESTAMOS_BAJA_...zip

=== Metadatos del paquete ===
  run_id                   : <uuid>
  generado_en              : 2026-06-27T12:00:00+00:00
  complejidad              : BAJA
  unidad                   : Prestamos
  modulo                   : PRE
  version_generador        : 0.1.0
  seed                     : 123

=== Contenido (42 archivos) ===
  manifest.xml                                                    2048 bytes
  01-codigo/cobol/ARPPRE001.cbl                                 10240 bytes
  ...

Total sin comprimir : 425,984 bytes
Total comprimido    : 89,142 bytes
```

---

## `providers` — Estado de proveedores LLM

**Propósito:** muestra la configuración activa sin exponer claves.

```powershell
altamira-gen providers
```

Salida esperada:

```
=== Proveedores LLM — estado de configuración ===
Proveedor activo : openai
Timeout          : 120s
Reintentos máx.  : 3

[OpenAI]
  Configuración  : INCOMPLETA
  Modelo         : gpt-4o
  API Key        : (no configurada)

[PwC GenAI Gateway]
  Configuración  : INCOMPLETA
  Modelo         : openai.gpt-4o-2024-11-20
  Base URL       : (no configurada)
  API Key        : (no configurada)
```

---

## `smoke-test` — Smoke tests sin LLM

**Propósito:** verifica los cuatro perfiles usando fixtures determinísticos, sin llamadas LLM reales.

### Parámetros

| Opción | Por defecto | Descripción |
|---|---|---|
| `--profiles` | `BAJA,MEDIA,ALTA,MUY_ALTA` | Perfiles a probar (separados por coma) |
| `--seed` | `42` | Semilla para reproducibilidad |
| `--output`, `-o` | `./output` | Directorio de salida para ZIPs |
| `--report-dir` | `./runs/smoke-tests` | Directorio base del reporte |

### Ejemplo

```powershell
altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42
```

Salida esperada:

```
[smoke-test] Perfiles: BAJA, MEDIA, ALTA, MUY_ALTA | seed=42
[smoke-test] [OK] BAJA — 3 programas, 12.3s
  ZIP   : output\packages\PAQ_ICBC_AR_PRESTAMOS_BAJA_...zip
  SHA256: <hash>
[smoke-test] [OK] MEDIA — 8 programas, 28.1s
[smoke-test] [OK] ALTA — 24 programas, 95.4s
[smoke-test] [OK] MUY_ALTA — 80 programas, 310.2s
[smoke-test] Reporte: runs\smoke-tests\<timestamp>\report.json
[smoke-test] RESULTADO GLOBAL: PASS
```

Exit code 0 = todos los perfiles PASS.
Exit code 1 = al menos un perfil FAIL.

### Reporte JSON

El archivo `report.json` incluye:

```json
{
  "overall_status": "PASS",
  "profiles_passed": 4,
  "profiles_failed": 0,
  "profiles_reduced_only": 0,
  "results": [...]
}
```
