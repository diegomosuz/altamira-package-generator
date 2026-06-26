"""Pruebas para XmlValidator."""


from altamira_gen.validation.xml_validator import XmlValidator


def test_valid_xml_no_issues(full_workspace):
    issues = XmlValidator().validate(full_workspace)
    assert not any(i.code == "XML-001" for i in issues)


def test_malformed_xml_is_error(full_workspace):
    ws = full_workspace.workspace
    ctm = ws / "04-batch" / "controlm" / "CMD_AR_TST_001.xml"
    ctm.write_text("<unclosed>\n", encoding="utf-8")
    issues = XmlValidator().validate(full_workspace)
    assert any(i.code == "XML-001" for i in issues)


def test_xxe_pattern_is_error(full_workspace):
    ws = full_workspace.workspace
    mapeo = ws / "03-repositorio" / "mapeo-componentes.xml"
    mapeo.write_text(
        '<?xml version="1.0"?>\n'
        '<!DOCTYPE foo SYSTEM "file:///etc/passwd">\n'
        "<root/>\n",
        encoding="utf-8",
    )
    issues = XmlValidator().validate(full_workspace)
    assert any(i.code == "XML-002" for i in issues)


def test_placeholder_in_xml_is_error(full_workspace):
    ws = full_workspace.workspace
    ctm = ws / "04-batch" / "controlm" / "CMD_AR_TST_001.xml"
    ctm.write_text(
        '<?xml version="1.0"?>\n'
        "<root><value>{{ valor }}</value></root>\n",
        encoding="utf-8",
    )
    issues = XmlValidator().validate(full_workspace)
    assert any(i.code == "XML-003" for i in issues)


def test_missing_xml_file_skipped(full_workspace):
    ws = full_workspace.workspace
    ctm = ws / "04-batch" / "controlm" / "CMD_AR_TST_001.xml"
    ctm.unlink()
    # El archivo faltante lo reporta ControlMValidator, no XmlValidator
    issues = XmlValidator().validate(full_workspace)
    # No debe haber XML-001 por un archivo faltante
    xml001 = [i for i in issues if i.code == "XML-001"]
    assert xml001 == []
