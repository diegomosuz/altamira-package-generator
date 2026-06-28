# Documento de handover técnico

---

## Qué resuelve este proyecto

`altamira-gen` genera paquetes sintéticos `.zip` de artefactos Altamira coherentes para
entornos bancarios IBM z/OS. Permite crear conjuntos de artefactos COBOL/JCL/DDL/XML
estructuralmente válidos para las unidades funcionales y niveles de complejidad requeridos,
sin incluir datos reales ni código productivo certificado.

**Caso de uso principal:** generar datasets sintéticos para pruebas de herramientas de análisis,
migración, o entrenamiento, donde se necesita volumen y variedad de artefactos Altamira
sin exponer código fuente real del banco.

---

## Cómo se ejecuta

```powershell
# Instalación
python -m venv .venv && .\.venv\Scripts\Activate.ps1 && pip install -e ".[dev]"

# Generación rápida (sin LLM)
altamira-gen generate `
  --complexity BAJA --unit "Prestamos" `
  --blueprint-file tests/fixtures/blueprints/prestamos_baja.json `
  --semantic-fixtures tests/fixtures/semantic/prestamos_baja `
  --seed 123 --output ./output

# Validación
altamira-gen validate (Get-ChildItem output\packages -Name | Select-Object -Last 1)

# Smoke test (verifica los 4 perfiles)
altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA
```

---

## Arquitectura en una línea

CLI Typer → QuantityAllocator + NameAllocator → FunctionalPlanner (LLM opcional) →
ArtifactRegistry → RenderCoordinator (Jinja2) → ExpansionCoordinator →
MetricsEngine → ValidationSuite (14 validadores) → RepairCoordinator (≤3 ciclos) →
ManifestBuilder → PackageBuilder (ZIP + SHA-256).

Ver [ARCHITECTURE.md](ARCHITECTURE.md) para el diagrama completo.

---

## Comandos principales

| Propósito | Comando |
|---|---|
| Generar paquete | `altamira-gen generate --complexity X --unit Y` |
| Validar ZIP | `altamira-gen validate <path>.zip` |
| Inspeccionar ZIP | `altamira-gen inspect <path>.zip` |
| Estado proveedores | `altamira-gen providers` |
| Smoke test | `altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA` |
| Lint | `python -m ruff check .` |
| Tipos | `python -m mypy src` |
| Tests | `python -m pytest` |

---

## Archivos clave

| Archivo | Propósito |
|---|---|
| `config/complexity_profiles.yaml` | Única fuente de verdad de rangos por perfil |
| `config/unit_modules.yaml` | Catálogo de unidades funcionales |
| `config/regulations_catalog.yaml` | Referencias regulatorias permitidas |
| `src/altamira_gen/cli.py` | Punto de entrada de todos los comandos |
| `src/altamira_gen/planning/complexity_profiles.py` | Carga y expone el YAML de perfiles |
| `src/altamira_gen/smoke/runner.py` | Smoke test runner |
| `src/altamira_gen/packaging/zip_inspector.py` | Validación de ZIPs |
| `tests/fixtures/blueprints/` | Blueprints JSON para los 4 perfiles |
| `SPEC_DECISIONS.md` | Decisiones de interpretación de la especificación |
| `FINAL_AUDIT_REPORT.md` | Auditoría final (Fase 10) |

---

## Estado actual (2026-06-27)

- **Versión:** 0.1.0
- **Fase:** 10 — Auditoría final completada
- **Tests:** 840 passing
- **Smoke test:** PASS (4 perfiles)
- **Docker:** operativo (imagen `altamira-gen:local`)
- **Matriz:** todos los perfiles dentro de rangos oficiales

---

## Riesgos y limitaciones

| Riesgo | Descripción | Mitigación |
|---|---|---|
| Compilación IBM | El COBOL generado no se certifica en IBM Enterprise COBOL ni precompiladores DB2/CICS | Documentado explícitamente; perfil `structural` |
| LLM real sin caché | Con LLM real sin caché, las respuestas semánticas varían entre ejecuciones | Usar caché LLM o modo fixture para reproducibilidad |
| Escala MUY_ALTA | Los smoke tests de MUY_ALTA generan ~353K LOC y tardan ~5 minutos | Normal; es la complejidad más alta del sistema |
| Catálogos estáticos | Las referencias regulatorias provienen de un catálogo versionado manual | Actualizar `regulations_catalog.yaml` periódicamente |
| Datos reales accidentales | Un operador podría pasar datos reales al LLM en los prompts | El validador `SECRET-001/002` detecta secretos en artefactos |

---

## Próximos pasos recomendados

1. **Ampliar catálogos:** agregar más unidades funcionales a `config/unit_modules.yaml` y más
   referencias regulatorias a `config/regulations_catalog.yaml`.

2. **Integración CI/CD:** configurar GitHub Actions o equivalente para ejecutar
   `ruff + mypy + pytest + smoke-test` en cada PR.

3. **Perfiles personalizados:** evaluar si se necesitan perfiles adicionales (ej. `MUY_BAJA`
   o `EXTREMA`) y agregarlos a `complexity_profiles.yaml` con sus rangos y fixtures.

4. **Templates adicionales:** extender las plantillas Jinja2 para soportar más variantes de
   programas COBOL o DDL específicos del entorno Altamira objetivo.

5. **Validación `gnucobol`:** habilitar el perfil opcional `gnucobol` para validación sintáctica
   de programas simples sin sentencias propietarias.

---

## Responsables

| Rol | Nombre | Contacto |
|---|---|---|
| Desarrollador principal | *Completar* | *Completar* |
| Responsable técnico | *Completar* | *Completar* |
| Propietario del producto | *Completar* | *Completar* |

Desarrollado por el equipo AI Factory Argentina de PwC.

---

## Dónde encontrar más información

- [README.md](../README.md) — punto de entrada
- [docs/GETTING_STARTED.md](GETTING_STARTED.md) — guía de 10 minutos
- [docs/ARCHITECTURE.md](ARCHITECTURE.md) — arquitectura detallada
- [docs/DIAGRAMS.md](DIAGRAMS.md) — diagramas Mermaid de arquitectura y flujos
- [docs/COMPLEXITY_MATRIX.md](COMPLEXITY_MATRIX.md) — matriz oficial
- [FINAL_AUDIT_REPORT.md](../FINAL_AUDIT_REPORT.md) — auditoría Fase 10
- [SPEC_DECISIONS.md](../SPEC_DECISIONS.md) — decisiones de especificación
