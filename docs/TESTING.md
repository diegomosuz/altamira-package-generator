# Testing

---

## Suite de calidad completa

```powershell
python -m ruff check .
python -m mypy src
python -m pytest
altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42
```

Los cuatro comandos deben pasar antes de declarar cualquier cambio como listo.

---

## `ruff check .` — Linting

Verifica estilo, imports no usados, nombres incorrectos y patrones problemáticos.

```powershell
python -m ruff check .
# Salida esperada: All checks passed
```

Para ver y aplicar correcciones automáticas:

```powershell
python -m ruff check . --fix
```

Configuración en `pyproject.toml` → `[tool.ruff]`.

---

## `mypy src` — Chequeo de tipos

Verifica anotaciones de tipos en los módulos de `src/altamira_gen/`.

```powershell
python -m mypy src
# Salida esperada: Success: no issues found in N source files
```

Configuración en `pyproject.toml` → `[tool.mypy]`. Incluye `disallow_untyped_defs=true` y
`warn_return_any=true`.

---

## `pytest` — Suite de pruebas

840 tests unitarios e integración. No realizan llamadas LLM reales.

```powershell
python -m pytest
# Salida esperada: 840 passed in ~100s
```

### Ejecutar subconjuntos

```powershell
# Solo tests rápidos (excluir smoke y docker)
python -m pytest -m "not slow and not docker" -q

# Tests de un módulo específico
python -m pytest tests/unit/validation/ -q

# Tests con cobertura
python -m pytest --cov=altamira_gen --cov-report=term-missing -q
```

### Estructura de tests

| Directorio | Contenido |
|---|---|
| `tests/unit/` | Tests de todos los módulos de `src/` |
| `tests/unit/llm/` | Proveedores LLM con mocks HTTP |
| `tests/unit/planning/` | Allocators, catálogos, blueprint |
| `tests/unit/validation/` | Los 14 validadores independientes |
| `tests/unit/smoke/` | SmokeTestRunner (unitario) |
| `tests/unit/test_matrix_alignment.py` | 12 tests de alineación con la matriz oficial |
| `tests/integration/` | Tests e2e BAJA, MEDIA, Fases 5-8 |
| `tests/fixtures/` | Blueprints JSON y modelos semánticos |

---

## `smoke-test` — Smoke tests de perfiles

Ejecuta la pipeline completa para los cuatro perfiles sin LLM real. Es la prueba más exhaustiva
y la que valida el cumplimiento de la matriz oficial.

```powershell
altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42
```

Criterio de aprobación:

```
overall_status: PASS
profiles_passed: 4
profiles_failed: 0
profiles_reduced_only: 0
```

Tiempo estimado: 10-15 minutos en hardware típico.

---

## Chequeo independiente de matriz

Verifica que los resultados del smoke test caen dentro de los rangos oficiales de
`config/complexity_profiles.yaml`:

```python
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.domain.models import ComplexityLevel

repo = ComplexityProfileRepository()
smoke_results = [
    ('BAJA',     3,  8507),
    ('MEDIA',    8,  31919),
    ('ALTA',     24, 173768),
    ('MUY_ALTA', 80, 353008),
]
for name, progs, loc in smoke_results:
    p = repo.get(ComplexityLevel(name))
    ok_progs = p.programs_total.contains(progs)
    ok_loc   = p.loc_system.contains(loc)
    print('%s: programas=%s LOC=%s' % (name, 'OK' if ok_progs else 'FAIL', 'OK' if ok_loc else 'FAIL'))
```

Salida esperada: todas las líneas terminan en `OK`.

---

## Interpretar fallos

### `ruff` falla

Corregir el issue reportado. La mayoría se corrigen automáticamente con `--fix`.

### `mypy` falla

El código tiene una anotación de tipo incorrecta o falta. Corregir antes de continuar.
No usar `# type: ignore` salvo que sea una limitación documentada del SDK externo.

### `pytest` falla

Identificar el test que falla. Los mensajes de error incluyen la sugerencia o el valor
real vs. esperado. Nunca saltear un test que falla (`pytest.mark.skip`) sin documentar el motivo.

### `smoke-test` FAIL en un perfil

Ver `fail_reasons` en el reporte JSON. Las causas más comunes son:
- LOC fuera de rango → revisar `target_loc` en el fixture de blueprint
- Ciclomática fuera de banda → revisar `target_cyclomatic`
- `coincide=False` por `classification_match=False` → el clasificador no coincide con el perfil

Ver también [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

---

## Validación manual de provider real

Esta prueba es opcional y requiere una clave de API válida. No forma parte de la suite
estándar de CI.

```powershell
# 1. Verificar configuración
altamira-gen providers

# 2. Generar con OpenAI real
altamira-gen generate `
  --complexity BAJA `
  --unit "Prestamos" `
  --provider openai `
  --seed 123 `
  --output ./output

# 3. Validar el ZIP resultante
$zip = (Get-ChildItem output\packages -Name | Sort-Object | Select-Object -Last 1)
altamira-gen validate "output\packages\$zip"
```

Criterio de aprobación:

```
[altamira-gen] STRUCTURAL_VALID: true
[altamira-gen] PROFILE_VALID:    true
```

La generación con `--provider openai` fue validada de punta a punta:
`STRUCTURAL_VALID: true`, `PROFILE_VALID: true`. El provider usa
`chat.completions.create()` con schema JSON normalizado mediante
`normalize_openai_strict_schema()` para garantizar compatibilidad con el modo
estricto de OpenAI Structured Outputs.
