"""Pruebas para WorkspaceInventoryBuilder."""

from altamira_gen.packaging.inventory import WorkspaceInventoryBuilder
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from tests.unit.validation.conftest import _minimal_blueprint


def _make_workspace(tmp_path):
    ws = tmp_path / "workspace"
    for layer in ["01-codigo/cobol", "02-parametria/ddl"]:
        (ws / layer).mkdir(parents=True)
    (ws / "01-codigo" / "cobol" / "TSTP001.cbl").write_text(
        "IDENTIFICATION DIVISION.\n", encoding="utf-8"
    )
    (ws / "02-parametria" / "ddl" / "TSTTAB1.sql").write_text(
        "CREATE TABLE T (ID INT);\n", encoding="utf-8"
    )
    return ws


def test_inventory_counts_files(tmp_path):
    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = _make_workspace(tmp_path)
    result = WorkspaceInventoryBuilder(ws, registry).build()
    assert result.total_files >= 2


def test_inventory_layer_names(tmp_path):
    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = _make_workspace(tmp_path)
    result = WorkspaceInventoryBuilder(ws, registry).build()
    layer_names = {layer.name for layer in result.layers}
    assert "01-codigo" in layer_names
    assert "02-parametria" in layer_names


def test_inventory_total_bytes_positive(tmp_path):
    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = _make_workspace(tmp_path)
    result = WorkspaceInventoryBuilder(ws, registry).build()
    assert result.total_bytes > 0


def test_inventory_missing_layer_has_zero_count(tmp_path):
    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "01-codigo" / "cobol").mkdir(parents=True)
    result = WorkspaceInventoryBuilder(ws, registry).build()
    layer_04 = next(lay for lay in result.layers if lay.name == "04-batch")
    assert layer_04.file_count == 0


def test_inventory_unregistered_files(tmp_path):
    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    (ws / "01-codigo" / "cobol").mkdir(parents=True)
    (ws / "01-codigo" / "cobol" / "UNKNOWN.cbl").write_text("TEST\n", encoding="utf-8")
    result = WorkspaceInventoryBuilder(ws, registry).build()
    assert any("UNKNOWN.cbl" in p for p in result.unregistered_files)
