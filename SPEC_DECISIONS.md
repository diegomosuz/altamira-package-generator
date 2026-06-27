# Decisiones de interpretación de la especificación

Estas decisiones deben quedar centralizadas en configuración y cubiertas por pruebas. No deben quedar implícitas en prompts.

## 1. Límites numéricos ambiguos
La especificación contiene solapamientos o huecos. Se adoptan estos límites canónicos:

- LOC por sistema:
  - BAJA: `<= 14045`
  - MEDIA: `14046..54847`
  - ALTA: `54848..248547`
  - MUY_ALTA: `>= 248548`

- Acoplamiento por componente:
  - BAJA: `<= 51`
  - MEDIA: `52..277`
  - ALTA: `278..1317`
  - MUY_ALTA: `>= 1318`

- Score del paquete:
  - BAJA: `<= 20`
  - MEDIA: `> 20 y <= 40`
  - ALTA: `> 40 y <= 60`
  - MUY_ALTA: `> 60`

## 2. Cantidad de reglas por complejidad
La especificación sólo fija el total global de 8 a 40. Para hacer la generación reproducible se adoptan rangos configurables:

- BAJA: 8–12
- MEDIA: 13–20
- ALTA: 21–30
- MUY_ALTA: 31–40

## 3. Unidad funcional no catalogada
La CLI acepta cualquier unidad. Si no existe en `unit_modules.yaml`:

1. usar `--module-code` si fue suministrado;
2. de lo contrario derivar un código de tres caracteres determinístico;
3. detectar colisiones;
4. registrar una advertencia en el resultado.

El LLM no decide el código físico.

## 4. Validez COBOL/JCL
`structural` es el perfil obligatorio y valida el subconjunto sintético generado, referencias, formato fijo y estructura.

`gnucobol` es opcional y sólo aplica a programas o versiones preprocesadas compatibles.

No declarar compatibilidad certificada con IBM Enterprise COBOL, precompiladores DB2/CICS, Control-M ni Altamira sin las herramientas y esquemas reales.

## 5. Realismo
“Indistinguible de un export real” se interpreta como objetivo de realismo estructural y semántico dentro de las convenciones disponibles.

Para afirmar equivalencia con un banco concreto se requieren muestras reales anonimizadas, esquemas XML, convenciones internas y validación de especialistas. La arquitectura debe permitir incorporar esos perfiles sin modificar el núcleo.

## 6. Referencias regulatorias
Sólo se permiten referencias incluidas en un catálogo local versionado y revisado. El LLM no puede inventar normativa.

## 7. Métricas
Las métricas válidas son las calculadas sobre los artefactos finales. Los objetivos del blueprint son sólo metas de generación.

## 8. Smoke tests ALTA y MUY_ALTA — pipeline completa (actualizado 2026-06-26)

A partir de la corrección de Fase 9, los perfiles ALTA y MUY_ALTA ejecutan la **pipeline
completa (Fases 5-8)** usando blueprints a escala real:

| Perfil   | Blueprint fixture              | Sistemas | Programas | Tablas |
|----------|-------------------------------|----------|-----------|--------|
| ALTA     | `tarjetas_alta_full.json`     | 2        | 16        | 30     |
| MUY_ALTA | `pagos_muy_alta_full.json`    | 4        | 80        | 40     |

### Feasibility del acoplamiento a escala completa

- **ALTA** (16 programas, 30 tablas): cada programa tiene 15 internos + 28 candidatos de tabla
  = 43 candidatos; `coupling_per_program.min=40` → necesita 36 < 43 ✓
  Por sistema: 8 × 40 = 320 ≥ 278 (`coupling_component.min`) ✓

- **MUY_ALTA** (80 programas, 40 tablas): cada programa tiene 79 internos + 38 candidatos de tabla
  = 117; `coupling_per_program.min=100` → necesita 96 < 117 ✓
  Por sistema: 20 × 100 = 2000 ≥ 1318 (`coupling_component.min`) ✓

### Corrección de `loc_system.max` en MUY_ALTA

El valor original `loc_system.max=600 000` era aritméticamente incompatible:
`20 × 4 × 8000 = 640 000 > 600 000`. Actualizado a `10 000 000`.

## 9. `coincide` — definición formal

`coincide` es la conjunción de **todas** las condiciones de PASS:

```
coincide = (
    program_target_loc_met
    AND package_loc_range_met
    AND system_cyclomatic_range_met
    AND system_coupling_range_met
    AND quantity_matrix_met
    AND package_generated       # ZIP + SHA-256 existen
    AND package_validated       # package_generated + validation_errors == 0
    AND fm.package_classification == requested_complexity
    AND validation_errors == 0
)
```

`_determine_full_status` retorna `PASS` si y solo si `all(flags.values()) and not fail_reasons`.

## 10. STRUCTURAL_VALID vs PROFILE_VALID en `validate <zip>`

| Flag               | Qué verifica                                                         |
|--------------------|----------------------------------------------------------------------|
| `STRUCTURAL_VALID` | ZIP íntegro, `manifest.xml` presente y XML válido, sin path traversal |
| `PROFILE_VALID`    | LOC total, ciclomática mediana y campo `clasificacion` del manifest coherentes con el perfil declarado |

- Ambos `true` → exit 0
- `STRUCTURAL_VALID=false` → exit 1
- `STRUCTURAL_VALID=true`, `PROFILE_VALID=false` → exit 1

## 11. Totales del paquete en `_check_compliance`

`programs_total` y `copybooks_total` del perfil se comparan contra los **totales del paquete**
(suma de todos los sistemas), no contra rangos por sistema. Los rangos `programs_per_system` y
`copybooks_per_system` son usados solo por `QuantityAllocator`.

## 12. Bandas ciclomáticas del sistema

Derivadas de `cyclomatic_system_max` en `config/complexity_profiles.yaml`:

| Nivel    | `cyclomatic_system_max` | Mediana del sistema |
|----------|------------------------|---------------------|
| BAJA     | 26                     | ≤ 26                |
| MEDIA    | 32                     | 27 – 32             |
| ALTA     | 41                     | 33 – 41             |
| MUY_ALTA | 78                     | ≥ 42 (sin límite)   |
