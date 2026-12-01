"""Stage procedure source files listed in schema.json."""

import filecmp
from pathlib import Path
import shutil

from .schema_file import ProjectSchema


def _procedure_paths(schema: ProjectSchema, database: str, target: str) -> list[str]:
    """List the target's create procedures after those of every foreign-key parent.

    Parents are followed transitively, depth first, so each parent's procedures
    come before its children's. Each target is visited once. A parent in a
    different database than the requested target raises ValueError.
    """
    databases = {entry.database: entry for entry in schema.databases}
    ordered: list[str] = []
    visited: set[tuple[str, str]] = set()

    def visit(database_name: str, target_name: str) -> None:
        if (database_name, target_name) in visited:
            return
        visited.add((database_name, target_name))
        schema_target = databases[database_name].targets[target_name]
        for foreign_key in schema_target.foreign_keys:
            if foreign_key.references_database != database:
                raise ValueError(
                    f"{database_name}.{target_name} references "
                    f"{foreign_key.references_database}.{foreign_key.references} in "
                    "another database; cross-database parents are not supported yet."
                )
            visit(foreign_key.references_database, foreign_key.references)
        ordered.extend(schema_target.create_procedures)

    visit(database, target)
    return ordered


def copy_procedure_files(
    project_root: Path, schema: ProjectSchema, database: str, target: str, output: Path,
) -> list[Path]:
    """Copy the target's and its foreign-key parents' procedures into output.

    Procedure paths come from schema.json, parents first (see _procedure_paths).
    Sources are copied unchanged, preserving names and files. The caller creates
    and checks output. Validate all sources and destinations before copying.
    Identical existing copies are reused; missing sources, paths outside the
    root, sources inside output, and filename or content conflicts raise an
    error. Return destination paths in that parents-first order.
    """
    root = project_root.resolve(strict=True)
    output = output.resolve(strict=True)
    source_paths = _procedure_paths(schema, database, target)

    sources: dict[Path, Path] = {}
    for source_path in source_paths:
        relative_path = Path(source_path.strip())
        if not source_path.strip() or relative_path.is_absolute() or relative_path.drive:
            raise ValueError("Procedure source paths must be non-empty and root-relative.")
        source = (root / relative_path).resolve(strict=True)
        if not source.is_relative_to(root) or source.is_relative_to(output):
            raise ValueError(
                "Procedure source must be inside the project, outside generate: "
                f"{source_path}"
            )
        if not source.is_file():
            raise ValueError(f"Procedure source is not a file: {source_path}")

        destination = output / relative_path.name
        if destination in sources and sources[destination] != source:
            raise ValueError(f"Procedure sources share the filename: {destination.name}")
        if destination.is_symlink():
            raise ValueError(f"Procedure destination must not be a symlink: {destination}")
        if destination.exists():
            if not destination.is_file() or not filecmp.cmp(
                source, destination, shallow=False
            ):
                raise ValueError(f"Procedure destination has conflicting content: {destination}")
        sources[destination] = source

    for destination, source in sources.items():
        if not destination.exists():
            shutil.copyfile(source, destination)
    return list(sources)
