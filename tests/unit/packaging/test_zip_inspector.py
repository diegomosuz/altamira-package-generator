"""Pruebas para ZipInspector y protección ZIP Slip."""

import zipfile
from pathlib import Path

import pytest

from altamira_gen.packaging.zip_inspector import (
    ZipSlipError,
    _safe_arc_name,
    extract_zip_safe,
    inspect_zip,
)


def _make_zip(path: Path, entries: dict[str, str]) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return path


def test_inspect_zip_valid_with_manifest(tmp_path):
    z = _make_zip(
        tmp_path / "test.zip",
        {"manifest.xml": '<?xml version="1.0"?><paquete><metadata/></paquete>'},
    )
    result = inspect_zip(z)
    assert result.manifest_present
    assert result.manifest_valid_xml
    assert result.is_valid


def test_inspect_zip_no_manifest(tmp_path):
    z = _make_zip(tmp_path / "test.zip", {"01-codigo/foo.cbl": "IDENTIFICATION DIVISION."})
    result = inspect_zip(z)
    assert not result.manifest_present
    assert not result.is_valid


def test_inspect_zip_invalid_xml(tmp_path):
    z = _make_zip(tmp_path / "test.zip", {"manifest.xml": "<unclosed>"})
    result = inspect_zip(z)
    assert result.manifest_present
    assert not result.manifest_valid_xml
    assert not result.is_valid


def test_inspect_zip_file_count(tmp_path):
    z = _make_zip(
        tmp_path / "test.zip",
        {
            "manifest.xml": '<?xml version="1.0"?><paquete/>',
            "01-codigo/a.cbl": "X",
            "02-parametria/b.sql": "Y",
        },
    )
    result = inspect_zip(z)
    assert len(result.entries) == 3


def test_inspect_zip_metadata_extracted(tmp_path):
    z = _make_zip(
        tmp_path / "test.zip",
        {
            "manifest.xml": (
                '<?xml version="1.0"?>'
                "<paquete><metadata>"
                "<run_id>R1</run_id>"
                "<unidad>Test</unidad>"
                "</metadata></paquete>"
            )
        },
    )
    result = inspect_zip(z)
    assert result.manifest_metadata.get("run_id") == "R1"
    assert result.manifest_metadata.get("unidad") == "Test"


def test_inspect_nonexistent_zip(tmp_path):
    result = inspect_zip(tmp_path / "ghost.zip")
    assert not result.is_valid
    assert any("no encontrado" in i.lower() for i in result.issues)


def test_safe_arc_name_allows_valid(tmp_path):
    base = tmp_path / "dest"
    base.mkdir()
    result = _safe_arc_name("01-codigo/foo.cbl", base)
    assert str(result).startswith(str(base))


def test_safe_arc_name_blocks_traversal(tmp_path):
    base = tmp_path / "dest"
    base.mkdir()
    with pytest.raises(ZipSlipError):
        _safe_arc_name("../../../etc/passwd", base)


def test_extract_zip_safe_works(tmp_path):
    z = _make_zip(
        tmp_path / "test.zip",
        {"manifest.xml": '<?xml version="1.0"?><paquete/>', "01-codigo/a.cbl": "CONTENT"},
    )
    dest = tmp_path / "out"
    extracted = extract_zip_safe(z, dest)
    assert "01-codigo/a.cbl" in extracted
    assert (dest / "01-codigo" / "a.cbl").read_text() == "CONTENT"
