# Validación

El sistema incluye una suite de 14 validadores independientes que verifican la coherencia
estructural, semántica y cruzada de los artefactos generados.

Ver el diagrama visual en [docs/DIAGRAMS.md — Flujo de validación](DIAGRAMS.md#5-flujo-de-validación).

---

## Validadores implementados

| Código | Validador | Qué verifica |
|---|---|---|
| `STRUCT-001..004` | **StructureValidator** | Cuatro capas del workspace, archivos registrados presentes, artefactos en la capa correcta, archivos no registrados |
| `NAME-001..003` | **NamingValidator** | Patrón `AR[PCRJM]{MOD3}{NNN3}`, DCLGEN `ARD{MOD3}{NNN3}`, nombres de tablas DB2 |
| `FMT-001..002` | **CobolFormatValidator** | Formato fijo columnas 7-72, tokens de plantilla sin renderizar, divisiones mínimas COBOL |
| `REF-001..002` | **CobolRefsValidator** | Todo `COPY` existe en el registro, todo `CALL` apunta a un programa registrado o externo declarado |
| `JCL-001..002` | **JclValidator** | Todo programa referenciado en JCL existe, jobs sin pasos vacíos |
| `CTRL-001` | **ControlMValidator** | Jobs Control-M referencian JCL existente, XML bien formado |
| `SQL-001..004` | **SqlValidator** | `EXEC SQL` contra DDL de tablas, DCLGEN coherente con DDL, columnas referenciadas existen |
| `TRACE-001..004` | **TraceabilityValidator** | Cada regla de negocio tiene programa, párrafo, XML de validación y tabla paramétrica cuando aplica |
| `XML-001..003` | **XmlValidator** | XML bien formado, sin tokens de plantilla Jinja2, sin DTD externo |
| `SNAP-001` | **SnapshotValidator** | CSV con columnas y tipos consistentes con el DDL |
| `METRIC-001..004` | **MetricsValidator** | LOC, ciclomática y acoplamiento dentro de los rangos del perfil |
| `SECRET-001..002` | **SecretAndSyntheticDataValidator** | Sin API keys, tokens, contraseñas ni datos personales reales en los artefactos |
| `REPO-001..003` | **RepositoryValidator** | Operativas, diálogos y validaciones XML coherentes con programas y reglas |
| `UNIQUE-001` | **UniqueNamesValidator** | Sin nombres físicos duplicados en el registro |

---

## Severidades

| Severidad | Significado | ¿Bloquea el ZIP? |
|---|---|---|
| `ERROR` | Incoherencia que invalida el paquete | Sí — el ZIP no se genera |
| `WARNING` | Observación que no impide la generación | No |

El ZIP final solo se construye si `validation_errors == 0`.

---

## Flags de validación de ZIP

### `STRUCTURAL_VALID`

Verifica que el ZIP:
- es un archivo ZIP válido y no está corrupto
- contiene `manifest.xml`
- `manifest.xml` es XML bien formado
- ningún nombre de entrada en el ZIP escapa del directorio base (protección ZIP Slip)

### `PROFILE_VALID`

Verifica que las métricas del `manifest.xml` sean coherentes con el perfil declarado:
- `total_loc` ∈ `[loc_system.min, loc_system.max]`
- `total_programas` ∈ `[programs_total.min, programs_total.max]`
- `total_copybooks` ∈ `[copybooks_total.min, copybooks_total.max]`
- `total_tablas` ∈ `[tables.min, tables.max]`
- `ciclomatica_mediana` ∈ banda del perfil
- `clasificacion` coincide con la `complejidad` del manifest

---

## Ciclo de reparación

Cuando la validación produce errores, el `RepairCoordinator` ejecuta hasta 3 ciclos:

1. **Reparación determinística**: corrige referencias rotas, formato COBOL, conteos
   y métricas por reglas programáticas. No invoca al LLM.

2. **Reparación semántica (LLM)**: solo si quedan inconsistencias que no pueden resolverse
   por reglas (ej. lógica contradictoria en una regla de negocio).

3. Regenera únicamente los artefactos afectados, recalcula métricas y revalida.

Si después de 3 ciclos persisten errores, la generación termina sin ZIP y el `result.json`
refleja el estado de fallo.

---

## Ejecutar validación sobre un ZIP

```powershell
altamira-gen validate output\packages\PAQ_ICBC_AR_PRESTAMOS_BAJA_20260627_120000.zip
```

Exit 0 = `STRUCTURAL_VALID=true AND PROFILE_VALID=true`.
Exit 1 = alguno de los dos es `false`.

---

## Ejecutar validación sobre un workspace

```powershell
altamira-gen validate output\workspace\<run_id> `
  --blueprint-file runs\<run_id>\blueprint.json
```

Ejecuta la suite completa de 14 validadores sobre los artefactos en el workspace.

---

## Interpretar el reporte de validación

El archivo `runs/<run_id>/validation-report.json` contiene todos los issues con:

```json
{
  "code": "REF-001",
  "severity": "ERROR",
  "category": "REFERENCES",
  "message": "COPY 'ARCXXX001' no encontrado en el registro",
  "file": "01-codigo/cobol/ARPPRE001.cbl",
  "artifact_id": "PGM-001",
  "suggestion": "Verificar que el copybook esté registrado en el ArtifactRegistry"
}
```

Cada issue incluye una `suggestion` accionable para facilitar la corrección.
