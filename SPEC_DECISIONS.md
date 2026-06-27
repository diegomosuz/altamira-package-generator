# Decisiones de interpretación de la especificación

Estas decisiones deben quedar centralizadas en configuración y cubiertas por pruebas. No deben quedar implícitas en prompts.

## 1. Matriz oficial Altamira (única fuente de verdad: `config/complexity_profiles.yaml`)

Todos los validadores (smoke-test, `validate`, `result.json`, `manifest.xml`, `coincide`,
`PROFILE_VALID`, `overall_status`) usan los rangos de `complexity_profiles.yaml`.

| Perfil   | Sistemas | Programas  | Copybooks   | JCL/PROC | Tablas  | LOC sistema       | Ciclomática/prog |
|----------|----------|-----------|------------|----------|---------|-------------------|-----------------|
| BAJA     | 1        | 3–6       | 4–8        | 1–3      | 2–4     | 8 000 – 14 000    | 2 – 26          |
| MEDIA    | 1–2      | 8–18      | 10–25      | 2–6      | 5–10    | 20 000 – 55 000   | 27 – 32         |
| ALTA     | 2–3      | 20–40     | 25–50      | 8–15     | 10–20   | 60 000 – 240 000  | 33 – 41         |
| MUY_ALTA | 3–5      | 40–80     | 50–120     | 15–30    | 20–40   | 250 000 – 500 000 | 42 – 78         |

Los límites anteriores (14 046/54 847/248 547) pertenecen al clasificador interno de LOC
(`classifier.py`, usado para etiquetar artefactos) y son independientes de los rangos del perfil.

- LOC por sistema (rangos de validación):
  - BAJA: `8 000–14 000`
  - MEDIA: `20 000–55 000`
  - ALTA: `60 000–240 000`
  - MUY_ALTA: `250 000–500 000`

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

## 8. Smoke tests ALTA y MUY_ALTA — pipeline completa

Los perfiles ALTA y MUY_ALTA ejecutan la **pipeline completa (Fases 5-8)** usando blueprints
a escala real alineados con la matriz oficial:

| Perfil   | Blueprint fixture              | Sistemas | Programas | Copybooks | Tablas | Jobs | target_loc/prog |
|----------|-------------------------------|----------|-----------|-----------|--------|------|-----------------|
| ALTA     | `tarjetas_alta_full.json`     | 2        | 24        | 30        | 20     | 10   | 7 000           |
| MUY_ALTA | `pagos_muy_alta_full.json`    | 4        | 80        | 60        | 40     | 15   | 4 000           |

LOC totales estimados: ALTA=168 000 ∈ [60 000,240 000]; MUY_ALTA=320 000 ∈ [250 000,500 000].

### Feasibility del acoplamiento a escala completa

- **ALTA** (24 programas, 20 tablas): cada programa tiene 23 internos + 20 candidatos de tabla
  = 43 candidatos; `coupling_per_program.min=40` → 40 ≤ 43 ✓
  Por sistema: 12 × 40 = 480 ∈ [278,1317] ✓

- **MUY_ALTA** (80 programas, 40 tablas): cada programa tiene 79 internos + 40 candidatos de tabla
  = 119; `coupling_per_program.min=100` → 100 ≤ 119 ✓
  Por sistema: 20 × 100 = 2000 ≥ 1318 (`coupling_component.min`) ✓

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

| Flag               | Qué verifica                                                                                      |
|--------------------|---------------------------------------------------------------------------------------------------|
| `STRUCTURAL_VALID` | ZIP íntegro, `manifest.xml` presente y XML válido, sin path traversal                            |
| `PROFILE_VALID`    | LOC total, total_programas, total_copybooks, total_tablas, ciclomática mediana y `clasificacion` del manifest coherentes con el perfil declarado en `complexity_profiles.yaml` |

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
