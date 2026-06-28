# Runbook operativo

Procedimientos estándar para operar el generador de paquetes Altamira.

Ver el diagrama visual en [docs/DIAGRAMS.md — Runbook operativo](DIAGRAMS.md#8-runbook-operativo).

---

## Generación normal de un paquete

> El flujo con `--provider openai` fue validado de punta a punta:
> `STRUCTURAL_VALID: true`, `PROFILE_VALID: true`.
> El proveedor usa `chat.completions.create()` con schema JSON normalizado.
> Nunca incluya la API key en consola compartida ni en commits.

### 1. Preparar el entorno

```powershell
cd altamira-package-generator
.\.venv\Scripts\Activate.ps1
```

### 2. Verificar configuración del proveedor

```powershell
altamira-gen providers
```

Si muestra `INCOMPLETA`, configurar el proveedor en `.env` o usar modo fixture.

### 3. Generar el paquete

**Con LLM real:**

```powershell
altamira-gen generate `
  --complexity MEDIA `
  --unit "Tarjetas" `
  --provider openai `
  --seed 42 `
  --output ./output
```

**Sin LLM (fixture, para pruebas):**

```powershell
altamira-gen generate `
  --complexity BAJA `
  --unit "Prestamos" `
  --blueprint-file tests/fixtures/blueprints/prestamos_baja.json `
  --semantic-fixtures tests/fixtures/semantic/prestamos_baja `
  --seed 123 `
  --output ./output
```

### 4. Validar el ZIP generado (obligatorio)

```powershell
$zip = (Get-ChildItem output\packages -Name | Sort-Object | Select-Object -Last 1)
altamira-gen validate "output\packages\$zip"
```

Debe mostrar:

```
[altamira-gen] STRUCTURAL_VALID: true
[altamira-gen] PROFILE_VALID:    true
```

Si alguno es `false`, el paquete no debe usarse.

### 5. Inspeccionar el contenido

```powershell
altamira-gen inspect "output\packages\$zip"
```

### 6. Registrar la evidencia

Los metadatos de la ejecución se guardan en:

```
runs/<run_id>/
  request.json          Parámetros de la generación
  blueprint.json        Blueprint generado
  registry.json         Registro de artefactos
  metrics.json          Métricas calculadas
  validation-report.json  Reporte de validación
  result.json           Resultado final con SHA-256
```

---

## Ubicación de los paquetes generados

```
output/
  packages/   PAQ_ICBC_AR_<unidad>_<complejidad>_<timestamp>.zip
  workspace/  <run_id>/  (workspace intermedio, eliminable tras validación)
```

---

## Limpieza de runs antiguos

Los directorios `runs/` y `output/workspace/` pueden crecer con el tiempo.

```powershell
# Ver runs ordenados por fecha
Get-ChildItem runs\ | Sort-Object LastWriteTime

# Eliminar runs más antiguos de 30 días
Get-ChildItem runs\ | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } | Remove-Item -Recurse -Force

# Eliminar workspaces intermedios (conservar packages/)
Remove-Item -Recurse -Force output\workspace\*
```

---

## Qué hacer si la generación falla

### Fallo en Fase 5 (render)

```
[altamira-gen] ERROR Fase 5: ...
```

Verificar:
- El directorio `--semantic-fixtures` existe y contiene archivos `PGM-NNN.json` válidos
- El blueprint JSON tiene el formato correcto

### Fallo en Fase 7 (validación con errores sin resolver)

```
[altamira-gen] Validación: X errores, Y warnings — hay errores sin resolver
[altamira-gen] Empaquetado omitido — hay errores de validación.
```

Revisar `runs/<run_id>/validation-report.json`. Cada issue incluye:
- `code`: código del validador (ej. `REF-001`)
- `message`: descripción del problema
- `file`: archivo afectado
- `suggestion`: acción recomendada

Si el error persiste tras 3 ciclos de reparación, puede indicar un fixture corrupto o una
inconsistencia en el blueprint. Ver [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

### Fallo en Fase 8 (empaquetado)

```
[altamira-gen] ERROR Fase 8: PackageBuildError: ...
```

Verificar espacio en disco y permisos de escritura en `./output`.

---

## Smoke test periódico

Ejecutar semanalmente o antes de un release:

```powershell
altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42 `
  --report-dir ./runs/smoke-tests
```

El reporte se guarda en `runs/smoke-tests/<timestamp>/report.json`.

---

## Evidencia a conservar para auditoría

Por cada paquete entregado, conservar:

1. El archivo ZIP: `output/packages/PAQ_...zip`
2. El hash SHA-256 (de `result.json` o del manifest)
3. `runs/<run_id>/result.json`
4. `runs/<run_id>/blueprint.json`
5. `runs/<run_id>/metrics.json`
6. `runs/<run_id>/validation-report.json`
