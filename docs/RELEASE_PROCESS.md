# Proceso de release

---

Ver el flujo completo en [docs/DIAGRAMS.md — Flujo de generate](DIAGRAMS.md#2-flujo-del-comando-generate).

---

## Checklist de release

Antes de crear un tag y distribuir una versión:

### 1. Calidad de código

```powershell
python -m ruff check .
python -m mypy src
python -m pytest
```

Los tres deben pasar sin errores.

### 2. Smoke test completo

```powershell
altamira-gen smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42
```

Debe producir:

```
overall_status: PASS
profiles_passed: 4
profiles_failed: 0
profiles_reduced_only: 0
```

### 3. Chequeo independiente de matriz

Verificar que los resultados del smoke test caen dentro de los rangos oficiales de
`config/complexity_profiles.yaml`. Ver la sección correspondiente en [TESTING.md](TESTING.md).

### 4. Validar ZIPs generados

```powershell
# Generar y validar un paquete de cada perfil
foreach ($comp in @("BAJA","MEDIA","ALTA","MUY_ALTA")) {
    altamira-gen generate `
      --complexity $comp --unit "Test" `
      --blueprint-file "tests/fixtures/blueprints/prestamos_baja.json" `
      --seed 42 --output ./output
    $zip = (Get-ChildItem output\packages -Name | Sort-Object | Select-Object -Last 1)
    altamira-gen validate "output\packages\$zip"
}
```

### 5. Docker build y smoke test en contenedor

```powershell
docker build -t altamira-gen:local .
docker run --rm altamira-gen:local --help

docker run --rm `
  -v "${PWD}/output:/app/output" `
  -v "${PWD}/runs:/app/runs" `
  altamira-gen:local `
  smoke-test --profiles BAJA,MEDIA,ALTA,MUY_ALTA --seed 42
```

### 5b. Validación con proveedor LLM real (opcional)

Si se dispone de una clave de API, verificar que la generación con proveedor real completa
la pipeline hasta ZIP:

> **Advertencia:** nunca pegue la API key en consola compartida ni en commits.

```powershell
altamira-gen providers   # verificar COMPLETA antes de continuar

altamira-gen generate `
  --complexity BAJA `
  --unit "Prestamos" `
  --provider openai `
  --seed 123 `
  --output ./output

$zip = (Get-ChildItem output\packages -Name | Sort-Object | Select-Object -Last 1)
altamira-gen validate "output\packages\$zip"
```

Criterio: `STRUCTURAL_VALID: true` y `PROFILE_VALID: true`.

### 6. Actualizar CHANGELOG

Agregar una entrada en `CHANGELOG.md` con:
- Número de versión
- Fecha (ISO 8601)
- Lista de cambios

### 7. Actualizar versión

Editar `pyproject.toml` → `version = "X.Y.Z"`.

### 8. Crear tag Git

```powershell
git add -A
git commit -m "chore: bump version to X.Y.Z"
git tag -a "vX.Y.Z" -m "Release X.Y.Z"
git push origin main --tags
```

---

## Versionado

Se usa [Semantic Versioning](https://semver.org/):

- **PATCH** (`0.1.1`): correcciones de bugs, ajustes de documentación
- **MINOR** (`0.2.0`): nuevas funcionalidades compatibles (nuevo perfil, nuevo validador)
- **MAJOR** (`1.0.0`): cambios de interfaz CLI, cambios en el formato del ZIP o el manifest

---

## Qué no hacer en un release

- No hacer release si `pytest` falla
- No hacer release si el smoke test produce `FAIL` o `REDUCED_ONLY`
- No incluir `.env` en el release
- No incluir datos reales de prueba en `tests/fixtures/`
- No cambiar la interfaz del manifest sin actualizar `validate_zip_profile()` y sus tests
