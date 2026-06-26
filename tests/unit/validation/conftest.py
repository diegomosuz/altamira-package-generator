"""Fixtures compartidos para las pruebas de validación."""

from pathlib import Path

import pytest

from altamira_gen.domain.blueprint import (
    BatchFlow,
    BmsDefinition,
    BusinessRule,
    ColumnDefinition,
    CopybookDefinition,
    ExternalDependency,
    JobDefinition,
    OnlineFlow,
    PackageBlueprint,
    ProgramBlueprint,
    RuleAction,
    RuleCondition,
    SystemBlueprint,
    TableDefinition,
)
from altamira_gen.domain.models import ComplexityLevel
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.validation.models import ValidationContext


def _minimal_blueprint(
    *,
    with_online_flow: bool = False,
    with_xml_validation: bool = False,
) -> PackageBlueprint:
    xml_val_id = "VALID001" if with_xml_validation else None
    rules = [
        BusinessRule(
            id="RN-001",
            name="Regla test",
            condition=RuleCondition(expression="x > 0"),
            action=RuleAction(description="ok"),
            priority=1,
            program_id="PGM-001",
            xml_validation_id=xml_val_id,
        )
    ]
    online_flows = []
    bms_maps = []
    if with_online_flow:
        online_flows = [
            OnlineFlow(
                id="FLOW-001",
                name="Flujo online",
                transaction_id="XACT",
            )
        ]
        bms_maps = [
            BmsDefinition(
                id="BMS-001",
                physical_name="ARMTST001",
                map_name="TSTMAP1",
                transaction_id="XACT",
            )
        ]
    return PackageBlueprint(
        id="bp-test",
        run_id="run-test",
        complexity=ComplexityLevel.BAJA,
        unit_name="Test",
        module_code="TST",
        systems=[
            SystemBlueprint(
                id="SYS-001",
                physical_name="TSTSYS",
                programs=[
                    ProgramBlueprint(
                        id="PGM-001",
                        physical_name="ARPTST001",
                        program_type="BATCH",
                        target_loc=500,
                        target_cyclomatic=2,
                        target_coupling=2,
                    )
                ],
                copybooks=[CopybookDefinition(id="CPB-001", physical_name="ARCTST001")],
                tables=[
                    TableDefinition(
                        id="TAB-001",
                        physical_name="TSTTAB1",
                        columns=[
                            ColumnDefinition(
                                name="ID", db2_type="INTEGER", primary_key=True
                            ),
                            ColumnDefinition(name="NOMBRE", db2_type="VARCHAR", length=50),
                        ],
                    )
                ],
            )
        ],
        jobs=[
            JobDefinition(
                id="JOB-001",
                physical_name="ARJTST001",
                step_program_ids=["PGM-001"],
            )
        ],
        batch_flows=[
            BatchFlow(
                id="BF-001",
                name="Flujo batch test",
                job_id="JOB-001",
                frequency="DAILY",
            )
        ],
        rules=rules,
        bms_maps=bms_maps,
        online_flows=online_flows,
        external_dependencies=[
            ExternalDependency(name="ALTAUDIT", dep_type="PROGRAM")
        ],
    )


@pytest.fixture
def blueprint():
    return _minimal_blueprint()


@pytest.fixture
def registry(blueprint):
    return ArtifactRegistry(blueprint)


@pytest.fixture
def ctx(tmp_path, blueprint, registry):
    ws = tmp_path / "workspace"
    ws.mkdir()
    return ValidationContext(
        workspace=ws,
        run_dir=tmp_path,
        blueprint=blueprint,
        registry=registry,
    )


@pytest.fixture
def full_workspace(tmp_path, blueprint, registry):
    """Workspace completo con todos los archivos mínimos."""
    ws = tmp_path / "workspace"

    # Crear capas
    for layer in [
        "01-codigo/cobol",
        "01-codigo/copybooks",
        "01-codigo/dclgen",
        "01-codigo/jcl",
        "02-parametria/ddl",
        "02-parametria/snapshots",
        "02-parametria/metadata",
        "03-repositorio/validaciones",
        "04-batch/controlm",
    ]:
        (ws / layer).mkdir(parents=True, exist_ok=True)

    # COBOL mínimo — nombre AR* Altamira
    _write_minimal_cobol(ws / "01-codigo/cobol/ARPTST001.cbl")

    # Copybook
    (ws / "01-codigo/copybooks/ARCTST001.cpy").write_text(
        "       01  WS-COPY PIC X(10).\n", encoding="utf-8"
    )

    # DCLGEN — nombre ARD{MOD}{NNN} con extensión .dclgen
    (ws / "01-codigo/dclgen/ARDTST001.dclgen").write_text(
        "       01  DCLTSTTAB1.\n"
        "           10 ID      PIC 9(9).\n"
        "           10 NOMBRE  PIC X(50).\n",
        encoding="utf-8",
    )

    # JCL
    (ws / "01-codigo/jcl/ARJTST001.jcl").write_text(
        "//ARJTST001 JOB\n"
        "//STEP1   EXEC PGM=ARPTST001\n"
        "//SYSOUT  DD SYSOUT=*\n",
        encoding="utf-8",
    )

    # DDL
    (ws / "02-parametria/ddl/TSTTAB1.sql").write_text(
        "CREATE TABLE DBOALT.TSTTAB1 (\n"
        "    ID      INTEGER NOT NULL,\n"
        "    NOMBRE  VARCHAR(50),\n"
        "    PRIMARY KEY (ID)\n"
        ");\n",
        encoding="utf-8",
    )

    # CSV snapshot
    (ws / "02-parametria/snapshots/TSTTAB1.csv").write_text(
        "ID,NOMBRE\n1,Test\n", encoding="utf-8"
    )

    # Metadata XML para el snapshot
    (ws / "02-parametria/metadata/TSTTAB1-META.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<snapshot-metadata>"
        "<tabla>TSTTAB1</tabla>"
        "<datos-sinteticos>true</datos-sinteticos>"
        "</snapshot-metadata>\n",
        encoding="utf-8",
    )

    # Validación XML auto-generada para RN-001 (VAL-AR-TST-001)
    (ws / "03-repositorio/validaciones/VAL-AR-TST-001.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<validacion>"
        "<id>VAL-AR-TST-001</id>"
        "<regla>RN-001</regla>"
        "</validacion>\n",
        encoding="utf-8",
    )

    # mapeo-componentes.xml
    (ws / "03-repositorio/mapeo-componentes.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<mapeo><componentes/></mapeo>\n",
        encoding="utf-8",
    )

    # Control-M — nombre CMD_AR_{MOD}_{NNN}
    (ws / "04-batch/controlm/CMD_AR_TST_001.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<DEFTABLE><JOB JOBNAME="ARJTST001"/></DEFTABLE>\n',
        encoding="utf-8",
    )

    return ValidationContext(
        workspace=ws,
        run_dir=tmp_path,
        blueprint=blueprint,
        registry=registry,
    )


def _write_minimal_cobol(path: Path, extra_lines: list[str] | None = None) -> None:
    """Escribe un COBOL mínimo válido con las cuatro divisiones."""
    lines = [
        "       IDENTIFICATION DIVISION.",
        "       PROGRAM-ID. ARPTST001.",
        "       ENVIRONMENT DIVISION.",
        "       DATA DIVISION.",
        "       WORKING-STORAGE SECTION.",
        "       01  WS-X PIC 9(4) VALUE ZERO.",
        "       PROCEDURE DIVISION.",
        "       0000-INICIO.",
        "           IF WS-X > 0",
        "               MOVE 1 TO WS-X",
        "           END-IF.",
        "           STOP RUN.",
    ]
    if extra_lines:
        lines.extend(extra_lines)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
