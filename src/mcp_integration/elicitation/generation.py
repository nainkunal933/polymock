"""Generation target, staging, and record count elicitation models and resolvers."""

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal, Mapping

from mcp.server.mcpserver import Elicit, Resolve
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, ConfigDict, Field, create_model, field_validator

from core import copy_procedure_files, normalize_target_options, normalize_values

from ._common import _remove_elicitation_metadata
from .project_root import ProjectRootInput


class GenerationTargetInput(BaseModel):
    """The table or collection selected from the host agent's options."""

    model_config = ConfigDict(
        json_schema_extra=_remove_elicitation_metadata,
        str_strip_whitespace=True,
    )

    target: str = Field(
        min_length=1,
        description="Choose the table or collection to target.",
    )


TARGET_VALUE_KEY = "target"


def supplied_target(values: Mapping[str, str] | None, options: list[str]) -> str | None:
    """Return the option named by values["target"], or None when it was not supplied.

    An exact match wins; otherwise a single case-insensitive match is accepted.
    A supplied name that matches no option raises a tool error listing the options.
    """
    raw = normalize_values(values).get(TARGET_VALUE_KEY)
    if raw is None:
        return None
    if raw in options:
        return raw
    matches = [option for option in options if option.casefold() == raw.casefold()]
    if len(matches) == 1:
        return matches[0]
    raise ToolError(
        f"values[{TARGET_VALUE_KEY!r}] {raw!r} is not a generation target; "
        f"choose one of: {', '.join(options)}."
    )


def request_generation_target(
    project_root: str,
    target_procedures: dict[str, list[str]],
    values: dict[str, str] | None = None,
) -> GenerationTargetInput | Elicit[GenerationTargetInput]:
    """Validate the inputs, then honor values["target"] or ask the user for a target.

    Options are the target_procedures names that map to at least one procedure.
    """
    try:
        resolved_root = ProjectRootInput(project_root=project_root)
        targets = [target for target, paths in target_procedures.items() if paths]
        if not targets:
            raise ValueError("No target in target_procedures has a creation procedure file.")
        options = normalize_target_options(targets)
    except ValueError as error:
        raise ToolError(str(error)) from error

    target = supplied_target(values, options)
    if target is not None:
        return GenerationTargetInput(target=target)

    def validate_target(value: str) -> str:
        if value not in options:
            raise ValueError("Choose one of the supplied target options.")
        return value

    choice_model = create_model(
        "GenerationTargetChoice",
        __base__=GenerationTargetInput,
        __validators__={"validate_target": field_validator("target")(validate_target)},
        target=(
            str,
            Field(
                description="Choose the table or collection to target.",
                json_schema_extra={"enum": options},
            ),
        ),
    )
    return Elicit(
        "Choose the table or collection to target in the project at: "
        f"{resolved_root.project_root}",
        choice_model,
    )


@dataclass(frozen=True, slots=True)
class PreparedGeneration:
    """Staged procedures for the selected target."""

    project_root: str
    target: str
    copied_files: tuple[str, ...]


def resolve_generation_target(
    project_root: str,
    target_procedures: dict[str, list[str]],
    selection: Annotated[GenerationTargetInput, Resolve(request_generation_target)],
) -> PreparedGeneration:
    """Stage the selected target's procedures before asking for a record count.

    Resolvers can run again when MCP requests resume. The copier reuses identical
    files, so preparing the same generation again preserves staged files.
    """
    try:
        resolved_root = ProjectRootInput(project_root=project_root)
        if selection.target not in target_procedures:
            raise ValueError(
                f"No procedure file mapping supplied for target: {selection.target}"
            )
        copied_files = copy_procedure_files(
            Path(resolved_root.project_root), target_procedures[selection.target]
        )
    except (OSError, ValueError) as error:
        raise ToolError(str(error)) from error
    return PreparedGeneration(
        project_root=resolved_root.project_root,
        target=selection.target,
        copied_files=tuple(str(path) for path in copied_files),
    )


class RecordCountChoice(BaseModel):
    """A preset record count or a request to enter a custom count."""

    model_config = ConfigDict(json_schema_extra=_remove_elicitation_metadata)

    choice: Literal["10", "50", "100", "Custom"] = Field(
        description="Choose how many records to create, or enter a custom count.",
    )


class RecordCountInput(BaseModel):
    """The positive whole-number count requested by the user."""

    model_config = ConfigDict(json_schema_extra=_remove_elicitation_metadata)

    record_count: int = Field(
        ge=1,
        strict=True,
        description="Number of records to create; enter a positive whole number.",
    )


RECORD_COUNT_VALUE_KEY = "record_count"


def supplied_record_count(values: Mapping[str, str] | None) -> int | None:
    """Return a context-supplied record count, or None when it was not supplied.

    Keys and values are trimmed like other context values; blank values count as
    not supplied. A supplied value must be a positive whole number.
    """
    raw = normalize_values(values).get(RECORD_COUNT_VALUE_KEY)
    if raw is None:
        return None
    if not (raw.isascii() and raw.isdigit()) or int(raw) < 1:
        raise ToolError(
            f"values[{RECORD_COUNT_VALUE_KEY!r}] must be a positive whole number; got {raw!r}."
        )
    return int(raw)


def request_record_count_choice(
    generation_target: Annotated[PreparedGeneration, Resolve(resolve_generation_target)],
    values: dict[str, str] | None = None,
) -> RecordCountChoice | None | Elicit[RecordCountChoice]:
    """Offer record-count choices after staging, unless context supplies a count."""
    if supplied_record_count(values) is not None:
        return None
    return Elicit(
        f"How many records would you like to create for {generation_target.target}? "
        "Choose 10, 50, 100, or Custom to enter another positive whole number.",
        RecordCountChoice,
    )


def resolve_record_count(
    choice: Annotated[RecordCountChoice | None, Resolve(request_record_count_choice)],
    values: dict[str, str] | None = None,
) -> RecordCountInput | Elicit[RecordCountInput]:
    """Honor a context-supplied count, resolve a preset, or ask for a custom count."""
    count = supplied_record_count(values)
    if count is not None:
        return RecordCountInput(record_count=count)
    if choice is None or choice.choice == "Custom":
        return Elicit(
            "How many records would you like to create? Enter a positive whole number.",
            RecordCountInput,
        )
    return RecordCountInput(record_count=int(choice.choice))
