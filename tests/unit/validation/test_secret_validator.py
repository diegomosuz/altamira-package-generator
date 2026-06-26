"""Pruebas para SecretAndSyntheticDataValidator."""



from altamira_gen.validation.secret_validator import SecretAndSyntheticDataValidator


def test_clean_workspace_no_secrets(full_workspace):
    issues = SecretAndSyntheticDataValidator().validate(full_workspace)
    secret001 = [i for i in issues if i.code == "SECRET-001"]
    assert secret001 == []


def test_openai_key_detected(full_workspace):
    ws = full_workspace.workspace
    cobol = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    content = cobol.read_text(encoding="utf-8")
    # Insertar patrón de API key de OpenAI (no real)
    fake_key = "sk-" + "A" * 48
    cobol.write_text(content + f"\n      * KEY {fake_key}", encoding="utf-8")
    issues = SecretAndSyntheticDataValidator().validate(full_workspace)
    assert any(i.code == "SECRET-001" for i in issues)


def test_bearer_token_detected(full_workspace):
    ws = full_workspace.workspace
    xml = ws / "03-repositorio" / "mapeo-componentes.xml"
    content = xml.read_text(encoding="utf-8")
    fake_token = "Bearer " + "A" * 40
    xml.write_text(content.replace("</mapeo>", f"<auth>{fake_token}</auth></mapeo>"))
    issues = SecretAndSyntheticDataValidator().validate(full_workspace)
    assert any(i.code == "SECRET-001" for i in issues)


def test_password_pattern_detected(full_workspace):
    ws = full_workspace.workspace
    sql = ws / "02-parametria" / "ddl" / "TSTTAB1.sql"
    content = sql.read_text(encoding="utf-8")
    sql.write_text(content + "\n-- password='supersecret123'\n", encoding="utf-8")
    issues = SecretAndSyntheticDataValidator().validate(full_workspace)
    assert any(i.code == "SECRET-001" for i in issues)


def test_email_with_real_domain_detected(full_workspace):
    ws = full_workspace.workspace
    cobol = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    content = cobol.read_text(encoding="utf-8")
    cobol.write_text(content + "\n      * CONTACT: usuario@gmail.com", encoding="utf-8")
    issues = SecretAndSyntheticDataValidator().validate(full_workspace)
    assert any(i.code == "SECRET-002" for i in issues)


def test_example_email_not_detected(full_workspace):
    ws = full_workspace.workspace
    cobol = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    content = cobol.read_text(encoding="utf-8")
    cobol.write_text(
        content + "\n      * CONTACT: usuario@example.com", encoding="utf-8"
    )
    issues = SecretAndSyntheticDataValidator().validate(full_workspace)
    secret002 = [i for i in issues if i.code == "SECRET-002"]
    assert secret002 == []
