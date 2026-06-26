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

## 8. Incompatibilidad de acoplamiento en smoke tests a escala reducida

El modelo de acoplamiento definido en §14 de CLAUDE.md cuenta destinos únicos (CALLs, tablas DB2, colas MQ, datasets). Este modelo es correcto y reproducible.

Sin embargo, los smoke tests de ALTA y MUY_ALTA ejecutan pipelines reducidas (3-4 programas) por tiempo y recursos. A esta escala, la suma de acoplamientos por sistema no puede alcanzar los rangos mínimos de `coupling_component`:

| Perfil   | coupling_component min | Programas fixture | Max alcanzable |
|----------|----------------------|-------------------|----------------|
| ALTA     | 278                  | 4                 | ~40            |
| MUY_ALTA | 1318                 | 3                 | ~27            |

A escala completa:
- MEDIA: 4-8 programas × 10 couplings = 40-80 ✓ dentro de [52, 277]
- ALTA: 8-20 programas × 10 couplings = 80-200 (parcial; llegar a 278 requiere ≥28 programas)
- MUY_ALTA: 20-50 programas × 10 couplings = 200-500 (parcial; 1318 requiere ≥132 programas únicos)

**Decisión:** Los perfiles ALTA y MUY_ALTA siempre producen `status=REDUCED_ONLY` en smoke tests porque no se puede ejecutar la pipeline completa a escala real. Nunca se fabrican métricas para simular cumplimiento. El SPEC marca FAIL en lugar de PASS para cualquier condición incumplida real.

Para certificar ALTA y MUY_ALTA se requieren fixtures de blueprint a escala completa y ejecución de Fases 5-8 completas. Los tests lentos (`@pytest.mark.slow`) son el punto de entrada para esto una vez disponibles los fixtures.
