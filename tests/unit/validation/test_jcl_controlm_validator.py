"""Pruebas para JclProcValidator y ControlMValidator."""


from altamira_gen.validation.controlm_validator import ControlMValidator
from altamira_gen.validation.jcl_validator import JclProcValidator

# ---------------------------------------------------------------------------
# JclProcValidator
# ---------------------------------------------------------------------------


def test_jcl_valid_no_errors(full_workspace):
    issues = JclProcValidator().validate(full_workspace)
    jcl_errors = [i for i in issues if i.code in ("JCL-001", "JCL-002")]
    assert jcl_errors == []


def test_jcl_unknown_program_is_error(full_workspace):
    ws = full_workspace.workspace
    jcl = ws / "01-codigo" / "jcl" / "ARJTST001.jcl"
    jcl.write_text(
        "//ARJTST001 JOB\n"
        "//STEP1   EXEC PGM=UNKNOWN\n"
        "//SYSOUT  DD SYSOUT=*\n",
        encoding="utf-8",
    )
    issues = JclProcValidator().validate(full_workspace)
    assert any(i.code == "JCL-001" for i in issues)


def test_jcl_known_program_no_error(full_workspace):
    issues = JclProcValidator().validate(full_workspace)
    jcl001 = [i for i in issues if i.code == "JCL-001"]
    assert jcl001 == []


# ---------------------------------------------------------------------------
# ControlMValidator
# ---------------------------------------------------------------------------


def test_controlm_valid_no_errors(full_workspace):
    issues = ControlMValidator().validate(full_workspace)
    ctm_errors = [i for i in issues if i.code in ("CTM-001", "CTM-002")]
    assert ctm_errors == []


def test_controlm_missing_file_is_error(full_workspace):
    ws = full_workspace.workspace
    ctm = ws / "04-batch" / "controlm" / "CMD_AR_TST_001.xml"
    ctm.unlink()
    issues = ControlMValidator().validate(full_workspace)
    assert any(i.code == "CTM-001" for i in issues)


def test_controlm_malformed_xml_is_error(full_workspace):
    ws = full_workspace.workspace
    ctm = ws / "04-batch" / "controlm" / "CMD_AR_TST_001.xml"
    ctm.write_text("<unclosed>", encoding="utf-8")
    issues = ControlMValidator().validate(full_workspace)
    assert any(i.code == "CTM-002" for i in issues)


def test_controlm_unknown_job_is_error(full_workspace):
    ws = full_workspace.workspace
    ctm = ws / "04-batch" / "controlm" / "CMD_AR_TST_001.xml"
    ctm.write_text(
        '<?xml version="1.0"?>\n'
        '<DEFTABLE><JOB JOBNAME="UNKNOWN01"/></DEFTABLE>\n',
        encoding="utf-8",
    )
    issues = ControlMValidator().validate(full_workspace)
    assert any(i.code == "CTM-004" for i in issues)
