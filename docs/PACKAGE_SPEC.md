# Especificación del paquete generado

> Los paquetes generados son **sintéticos Altamira-like**. Son coherentes estructuralmente
> y semánticamente dentro del subconjunto generado, pero no son código productivo certificado
> para compilar o ejecutar en IBM z/OS.

---

## Nombre del archivo ZIP

```
PAQ_ICBC_AR_{UNIDAD}_{COMPLEJIDAD}_{TIMESTAMP}.zip
```

Ejemplo: `PAQ_ICBC_AR_PRESTAMOS_BAJA_20260627_120000.zip`

---

## Estructura interna del ZIP

```
PAQ_ICBC_AR_PRESTAMOS_BAJA_20260627_120000.zip
├── manifest.xml                        Metadatos, métricas, inventario
├── 01-codigo/                          Código fuente
│   ├── cobol/        ARPPRE001.cbl     Programas COBOL
│   ├── copybooks/    ARCPRE001.cpy     Copybooks
│   ├── dclgen/       ARDPRE001.dclgen  DCLGEN generados de tablas DB2
│   ├── jcl/          ARJPRE001.jcl     JCL de ejecución
│   ├── procs/        ARRPRE001.proc    PROCs reutilizables
│   └── bms/          ARMPRE001.bms     Mapas BMS (CICS)
├── 02-parametria/                      Datos y parámetros
│   ├── ddl/          TBL_PRE_001.sql   DDL de tablas DB2
│   ├── snapshots/    TBL_PRE_001.csv   Datos de prueba en CSV
│   └── metadata/     TBL_PRE_001-META.xml  Metadatos de tabla
├── 03-repositorio/                     Repositorio de artefactos
│   ├── operativas/   OPE_PRE_001.xml   Operativas (especificación funcional)
│   ├── dialogos/     DLG_PRE_001.xml   Diálogos (flujos de pantalla)
│   ├── validaciones/ VAL_PRE_001.xml   Reglas de validación XML
│   └── mapeo-componentes.xml           Mapa global de componentes
└── 04-batch/                           Control de batch
    └── controlm/     CTM_PRE_001.xml   Definiciones Control-M
```

---

## Nomenclatura de artefactos (convención ICBC/Altamira)

Todos los nombres físicos siguen el patrón `AR[TIPO][MOD3][NNN3]` (9 caracteres):

| Tipo | Letra | Ejemplo | Artefacto |
|---|---|---|---|
| Programa | `P` | `ARPPRE001` | Programa COBOL principal |
| Copybook | `C` | `ARCPRE001` | Copybook compartido |
| Proc | `R` | `ARRPRE001` | PROC JCL reutilizable |
| Job | `J` | `ARJPRE001` | JCL de ejecución |
| BMS Map | `M` | `ARMPRE001` | Mapa de pantalla BMS |
| DCLGEN | `D` | `ARDPRE001` | DCLGEN de tabla DB2 |

`MOD3` = código de 3 caracteres de la unidad funcional (ej. `PRE` para Préstamos).
`NNN3` = número de secuencia de 3 dígitos (001–999).

---

## Tipos de artefactos generados

### Programas COBOL (`.cbl`)

Programas en formato fijo COBOL 85, columnas 1-80, lógica en columnas 7-72.
Contienen las cuatro divisiones mínimas: IDENTIFICATION, ENVIRONMENT, DATA, PROCEDURE.
Las reglas de negocio se materializan en secciones y párrafos identificables.

### Copybooks (`.cpy`)

Estructuras de datos compartidas. Se referencian con `COPY` desde los programas.
El validador verifica que todo `COPY` exista en el registro.

### DCLGEN (`.dclgen`)

Declaraciones de tablas DB2 generadas automáticamente desde el DDL.
El validador verifica consistencia entre DCLGEN y DDL.

### JCL (`.jcl`) y PROCs (`.proc`)

Jobs JCL con pasos de ejecución. Los pasos referencian programas registrados.
El validador verifica que todo programa referenciado en JCL exista.

### Mapas BMS (`.bms`)

Mapas de pantallas para flujos CICS. Se asocian a diálogos del repositorio.

### DDL (`.sql`)

Sentencias `CREATE TABLE` en SQL para tablas DB2.
Los `EXEC SQL` de los programas COBOL se validan contra estas definiciones.

### Snapshots CSV (`.csv`)

Datos de prueba con las columnas del DDL. Permiten tests de carga.

### XML de validación (`03-repositorio/validaciones/`)

Un archivo XML por regla de negocio. Documentan condición, acción y el programa/párrafo
donde se implementa. Son trazables desde COBOL.

### Control-M XML (`04-batch/controlm/`)

Definiciones de scheduling para los jobs batch.

---

## Archivos de metadatos

### `manifest.xml`

Generado automáticamente. Contiene:

```xml
<paquete>
  <metadata>
    <run_id>...</run_id>
    <generado_en>2026-06-27T12:00:00+00:00</generado_en>
    <complejidad>BAJA</complejidad>
    <unidad>Prestamos</unidad>
    <modulo>PRE</modulo>
    <version_generador>0.1.0</version_generador>
    <seed>123</seed>
  </metadata>
  <metricas>
    <total_loc>8507</total_loc>
    <ciclomatica_mediana>6.00</ciclomatica_mediana>
    <acoplamiento_total>45</acoplamiento_total>
    <total_programas>3</total_programas>
    <total_copybooks>4</total_copybooks>
    <total_tablas>2</total_tablas>
    <clasificacion>BAJA</clasificacion>
  </metricas>
  <inventario>...</inventario>
  <validacion>...</validacion>
</paquete>
```

### `result.json` (en `runs/<run_id>/`)

Resultado completo de la ejecución: blueprint, métricas, validación, ruta del ZIP y SHA-256.

### `metrics.json` (en `runs/<run_id>/`)

Métricas detalladas por programa: LOC, ciclomática, acoplamiento.

---

## SHA-256

El SHA-256 del ZIP se calcula tras el empaquetado y se incluye en:
- `result.json` → campo `zip_sha256`
- `manifest.xml` → campo `<sha256_zip>`
- salida de consola del comando `generate`

Verificación manual:

```powershell
(Get-FileHash "output\packages\PAQ_...zip" -Algorithm SHA256).Hash
```
