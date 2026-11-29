"""Machine-readable project schema written by the host agent during analysis.

`.polymock/schema.json` is the structured companion to `.polymock/schema.md`.
It records only what Polymock code needs to generate and populate data for any
target: classification, create procedures, keys, and relationships. The models
here are the contract: their JSON Schema is rendered into the analysis prompt,
and the same models validate the file when it is loaded.
"""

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
        description="Exact name of the parent target, as used in targets.",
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

    data_model: DataModel
    engine: Name = Field(description="Source-identified database engine, e.g. SQL Server.")
    database: Name | None = Field(
        default=None,
        description="Source-declared database name, or null when none is declared.",
    )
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


class ProjectSchema(_SchemaModel):
    """Top-level contents of .polymock/schema.json."""

    version: Literal[1] = Field(description="Schema file format version. Always 1.")
    databases: list[Name] = Field(
        description="All source-declared database names, deduplicated in discovery order.",
    )
    targets: dict[Name, Target] = Field(
        description="Every table or collection, keyed by its exact source-qualified name.",
    )

    @model_validator(mode="after")
    def _known_references(self) -> "ProjectSchema":
        for name, target in self.targets.items():
            for foreign_key in target.foreign_keys:
                if foreign_key.references not in self.targets:
                    raise ValueError(
                        f"{name} references unknown target {foreign_key.references!r}."
                    )
        return self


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
