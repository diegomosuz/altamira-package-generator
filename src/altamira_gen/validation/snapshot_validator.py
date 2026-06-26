"""SnapshotMetadataValidator: verifica metadata XML por cada snapshot CSV."""

from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)


def _err(
    code: str,
    msg: str,
    *,
    severity: ValidationSeverity = ValidationSeverity.ERROR,
    file: str | None = None,
    suggestion: str | None = None,
) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=severity,
        category=ValidationCategory.STRUCTURE,
        message=msg,
        file=file,
        suggestion=suggestion,
    )


class SnapshotMetadataValidator:
    """Verifica que cada snapshot CSV tenga su XML de metadata correspondiente."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        for sys_bp in ctx.blueprint.systems:
            for tbl in sys_bp.tables:
                csv_rel = f"02-parametria/snapshots/{tbl.physical_name}.csv"
                meta_rel = f"02-parametria/metadata/{tbl.physical_name}-META.xml"

                csv_path = ws / csv_rel
                meta_path = ws / meta_rel

                if not csv_path.is_file():
                    issues.append(
                        _err(
                            "SNAP-001",
                            f"Snapshot CSV ausente para tabla {tbl.physical_name!r}: "
                            f"{csv_rel}",
                            file=csv_rel,
                            suggestion="Renderizar el snapshot con render_snapshot()",
                        )
                    )
                    continue

                if not meta_path.is_file():
                    issues.append(
                        _err(
                            "SNAP-002",
                            f"Metadata XML ausente para snapshot {tbl.physical_name!r}: "
                            f"{meta_rel}",
                            file=meta_rel,
                            suggestion=(
                                "Generar metadata con render_snapshot_metadata() "
                                "junto al snapshot CSV"
                            ),
                        )
                    )

        return issues
