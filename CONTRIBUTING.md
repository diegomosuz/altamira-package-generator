# Guía de contribución

---

## Estilo de código

El proyecto usa `ruff` para lint y `mypy` para chequeo de tipos. Ambos deben pasar antes de
cualquier commit:

```powershell
python -m ruff check .
python -m mypy src
```

### Reglas de estilo

- Python 3.12+; usar `match`, `StrEnum`, type hints modernos
- Líneas de máximo 100 caracteres (`pyproject.toml` → `line-length = 100`)
- Imports ordenados con isort integrado en ruff
- Anotaciones de tipo en todas las funciones públicas (`disallow_untyped_defs = true`)
- Sin comentarios que expliquen qué hace el código; solo comentar el *por qué* cuando
  no es obvio

---

## Flujo de trabajo

### Branches

```
main          rama principal; solo cambios aprobados
feature/xxx   nueva funcionalidad
fix/xxx       corrección de bug
docs/xxx      cambios solo de documentación
```

### Commits

Usar [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: agregar validador de tipos de datos CSV
fix: corregir sentinel ZIP Slip en Windows
docs: actualizar COMPLEXITY_MATRIX con rangos actuales
test: agregar test de alineación para perfil ALTA
chore: bump version to 0.2.0
refactor: extraer lógica de sanitización a _sanitize_url
```

### Proceso de PR

1. Crear branch desde `main`
2. Implementar el cambio
3. Agregar tests (el test debe fallar antes del cambio, pasar después)
4. Ejecutar la suite completa:
   ```powershell
   python -m ruff check .
   python -m mypy src
   python -m pytest
   altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42
   ```
5. Actualizar `CHANGELOG.md`
6. Abrir PR con descripción del cambio y evidencia de tests

---

## Cómo agregar un perfil de complejidad

1. Agregar la entrada en `config/complexity_profiles.yaml` con todos los campos requeridos
2. Crear el fixture de blueprint correspondiente en `tests/fixtures/blueprints/`
3. Crear los fixtures semánticos en `tests/fixtures/semantic/`
4. Agregar el perfil al smoke runner (`smoke/runner.py`) si aplica
5. Agregar tests de alineación en `tests/unit/test_matrix_alignment.py`

---

## Cómo agregar un validador

1. Crear el módulo en `src/altamira_gen/validation/`
2. Implementar el protocolo `Validator`:
   ```python
   class MiValidator:
       def validate(self, ctx: ValidationContext) -> list[ValidationIssue]: ...
   ```
3. Definir códigos de error estables (`MI-001`, `MI-002`, etc.)
4. Registrar el validador en `ValidationSuite` (`validation/suite.py`)
5. Agregar tests en `tests/unit/validation/test_mi_validator.py`
6. Documentar el validador en [docs/VALIDATION.md](docs/VALIDATION.md)

---

## Cómo agregar una unidad funcional

1. Agregar la entrada en `config/unit_modules.yaml`:
   ```yaml
   - name: "Nueva Unidad"
     code: "NUE"
     description: "Descripción de la unidad"
   ```
2. El código debe ser 3 caracteres A-Z0-9, único en el catálogo
3. Verificar con tests existentes que la nueva entrada no genera colisiones

---

## Cómo agregar referencias regulatorias

Agregar en `config/regulations_catalog.yaml`. El LLM solo puede referenciar entradas
existentes en este catálogo. No inventar números de resoluciones o comunicaciones.

---

## Tests

Todo cambio debe ir acompañado de tests. Los tests no deben:
- Realizar llamadas LLM reales (usar `FakeLLMProvider` o mocks HTTP)
- Depender de archivos externos no versionados
- Usar `pytest.mark.skip` sin justificación documentada

La cobertura no es un objetivo en sí mismo, pero cada validador y función pública de negocio
debe tener al menos un test unitario.

---

## Definition of Done

Un cambio se considera terminado solo cuando:

- [ ] Está implementado
- [ ] Tiene tests
- [ ] `ruff check .` pasa
- [ ] `mypy src` pasa
- [ ] `pytest` pasa (840+ tests)
- [ ] `smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA` pasa
- [ ] `CHANGELOG.md` actualizado
- [ ] Documentación relevante actualizada
- [ ] Sin secretos ni rutas absolutas hardcodeadas
- [ ] Sin `TODO`/`FIXME` en código de producción
