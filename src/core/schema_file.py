"""Machine-readable project schema written by the host agent during analysis.

`.polymock/schema.json` is the structured companion to `.polymock/schema.md`.
It records only what Polymock code needs to generate and populate data for any
target: each database's classification and targets, plus each target's create
procedures, keys, and relationships. The models
here are the contract: their JSON Schema is rendered into the analysis prompt,
and the same models validate the file when it is loaded.
"""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

from .schemas import DataModel

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class _SchemaModel(BaseModel):
    """Strict base: unknown fields are rejected so typos fail validation."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ForeignKey(_SchemaModel):
    """A relationship from a target's fields to another target's key fields."""

    columns: list[Name] = Field(
        min_length=1,
        description="Child fields in this target, in key order.",
    )
    references: Name = Field(
        description="Exact name of the parent target, as used in its database's targets.",
    )
    references_database: Name = Field(
        description=(
            "Name of the database that contains the parent target: this target's "
            "own database name when the parent is in the same database."
        ),
    )
    referenced_columns: list[Name] = Field(
        min_length=1,
        description="Parent key fields, in the same order as columns.",
    )
    parameters: list[Name] | None = Field(
        default=None,
        description=(
            "Create procedure input parameter names, without @, that supply each "
            "child field, in the same order as columns. Null when no create "
            "procedure supplies them."
        ),
    )
    nullable: bool = Field(description="Whether every child field allows NULL or omission.")
    declared: bool = Field(
        description="True for a source-declared constraint; false for an inferred relationship.",
    )

    @model_validator(mode="after")
    def _matching_lengths(self) -> "ForeignKey":
        if len(self.referenced_columns) != len(self.columns):
            raise ValueError("referenced_columns must have one entry per column.")
        if self.parameters is not None and len(self.parameters) != len(self.columns):
            raise ValueError("parameters must have one entry per column.")
        return self


class Target(_SchemaModel):
    """A table or collection and the facts needed to generate its records."""

    create_procedures: list[Name] = Field(
        description=(
            "Root-relative, forward-slash paths to create/insert procedure source "
            "files for this target. Empty when none exist. Never read/update/delete."
        ),
    )
    primary_key: list[Name] = Field(
        description="Primary key fields in key order; empty when none is declared.",
    )
    foreign_keys: list[ForeignKey] = Field(
        default_factory=list,
        description="Relationships to parent targets; empty when there are none.",
    )

    @field_validator("create_procedures")
    @classmethod
    def _relative_paths(cls, paths: list[str]) -> list[str]:
        for path in paths:
            pure = PurePosixPath(path)
            if "\\" in path or pure.is_absolute() or ".." in pure.parts:
                raise ValueError(f"Procedure paths must be root-relative with forward slashes: {path}")
        return paths


class Database(_SchemaModel):
    """A source-declared database, its classification, and its targets."""

    database: Name = Field(description="Source-declared database name.")
    data_model: DataModel
    engine: Name = Field(description="Source-identified database engine, e.g. SQL Server.")
    targets: dict[Name, Target] = Field(
        description=(
            "Every table or collection in this database, keyed by its exact "
            "source-qualified name. Names may repeat in other databases."
        ),
    )


class ProjectSchema(_SchemaModel):
    """Top-level contents of .polymock/schema.json."""

    version: Literal[1] = Field(description="Schema file format version. Always 1.")
    databases: list[Database] = Field(
        description="All source-declared databases, in discovery order, with unique names.",
    )

    @model_validator(mode="after")
    def _known_references(self) -> "ProjectSchema":
        by_name = {database.database: database for database in self.databases}
        if len(by_name) != len(self.databases):
            raise ValueError("Database names must be unique.")
        for database in self.databases:
            for name, target in database.targets.items():
                for foreign_key in target.foreign_keys:
                    parent_database = foreign_key.references_database
                    parent = by_name.get(parent_database)
                    if parent is None or foreign_key.references not in parent.targets:
                        raise ValueError(
                            f"{database.database}.{name} references unknown target "
                            f"{parent_database}.{foreign_key.references}."
                        )
        return self


@dataclass(frozen=True, slots=True)
class GenerationCandidate:
    """A schema.json target that has create procedures, with its display label.

    label is the plain target name, or "<database>.<target>" when the same name
    has create procedures in more than one database.
    """

    label: str
    database: Database
    name: str
    target: Target


def generation_candidates(schema: ProjectSchema) -> list[GenerationCandidate]:
    """List targets with at least one create procedure, in file order.

    Targets with no create procedures are skipped. A name that appears in
    several databases among the listed targets is labeled with its database.
    """
    listed = [
        (database, name, target)
        for database in schema.databases
        for name, target in database.targets.items()
        if target.create_procedures
    ]
    counts: dict[str, int] = {}
    for _, name, _ in listed:
        counts[name] = counts.get(name, 0) + 1
    return [
        GenerationCandidate(
            label=name if counts[name] == 1 else f"{database.database}.{name}",
            database=database,
            name=name,
            target=target,
        )
        for database, name, target in listed
    ]


def project_schema_json_schema() -> dict[str, object]:
    """Return the JSON Schema the host agent must follow for schema.json."""
    return ProjectSchema.model_json_schema()


def load_project_schema(project_root: Path) -> ProjectSchema:
    """Load and validate <project_root>/.polymock/schema.json.

    Raise ValueError naming the file when it is missing, unreadable, or does not
    match ProjectSchema, so callers can ask for analyze to be run again.
    """
    path = project_root / ".polymock" / "schema.json"
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as error:
        raise ValueError(f"{path} is missing; run analyze to create it.") from error
    except OSError as error:
        raise ValueError(f"{path} cannot be read: {error}") from error
    try:
        return ProjectSchema.model_validate_json(text)
    except ValidationError as error:
        raise ValueError(f"{path} is invalid; run analyze again.\n{error}") from error
