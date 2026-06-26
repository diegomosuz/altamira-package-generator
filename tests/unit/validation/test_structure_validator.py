"""Pruebas para StructureValidator."""



from altamira_gen.validation.models import ValidationSeverity
from altamira_gen.validation.structure import StructureValidator


def test_missing_required_layers(ctx):
    # workspace vacío → capas faltantes
    validator = StructureValidator()
    issues = validator.validate(ctx)
    codes = [i.code for i in issues]
    assert "STRUCT-001" in codes


def test_no_errors_with_full_workspace(full_workspace):
    validator = StructureValidator()
    issues = validator.validate(full_workspace)
    errors = [i for i in issues if i.severity == ValidationSeverity.ERROR]
    # No debe haber STRUCT-001 ni STRUCT-002
    struct_errors = [
        i for i in errors if i.code in ("STRUCT-001", "STRUCT-002")
    ]
    assert struct_errors == []


def test_unregistered_file_is_warning(full_workspace):
    ws = full_workspace.workspace
    # Agregar archivo no registrado
    extra = ws / "01-codigo" / "cobol" / "EXTRAFILE.cbl"
    extra.write_text("       IDENTIFICATION DIVISION.\n", encoding="utf-8")
    validator = StructureValidator()
    issues = validator.validate(full_workspace)
    warnings = [i for i in issues if i.code == "STRUCT-004"]
    assert len(warnings) >= 1


def test_missing_artifact_file(full_workspace):
    # Eliminar el archivo COBOL del programa
    ws = full_workspace.workspace
    cobol_path = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    cobol_path.unlink()
    validator = StructureValidator()
    issues = validator.validate(full_workspace)
    codes = [i.code for i in issues]
    assert "STRUCT-002" in codes


def test_required_layers_listed_in_issues(ctx):
    validator = StructureValidator()
    issues = validator.validate(ctx)
    struct001 = [i for i in issues if i.code == "STRUCT-001"]
    # Hay varias capas requeridas
    assert len(struct001) >= 3
