"""Stage procedure source files listed in schema.json."""

import filecmp
from pathlib import Path
import shutil

from .schema_file import ProjectSchema


def ordered_targets(
    schema: ProjectSchema, database: str, target: str,
) -> list[tuple[str, str]]:
    """List the target and its foreign-key parents as (database, name), parents first.

    Parents are followed transitively, depth first, so each parent comes before
    its children and the target comes last. Each target is visited once. A
    parent in a different database than the requested target raises ValueError.
    """
    databases = {entry.database: entry for entry in schema.databases}
    ordered: list[tuple[str, str]] = []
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
        ordered.append((database_name, target_name))

    visit(database, target)
    return ordered


def ordered_procedure_paths(
    schema: ProjectSchema, targets: list[tuple[str, str]],
) -> list[str]:
    """List the create procedures of the given (database, name) targets, in order."""
    databases = {entry.database: entry for entry in schema.databases}
    return [
        path
        for database_name, target_name in targets
        for path in databases[database_name].targets[target_name].create_procedures
    ]


def stage_procedure_files(
    project_root: Path, source_paths: list[str], output: Path,
) -> list[Path]:
    """Copy the given root-relative procedure files into output, in order.

    Sources are copied unchanged, preserving names and files. The caller creates
    and checks output. Validate all sources and destinations before copying.
    Identical existing copies are reused; missing sources, paths outside the
    root, sources inside output, and filename or content conflicts raise an
    error. Return destination paths in the order of source_paths.
    """
    root = project_root.resolve(strict=True)
    output = output.resolve(strict=True)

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
