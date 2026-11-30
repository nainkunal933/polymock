"""Generation target elicitation: schema.json loading, model, and resolver."""

from pathlib import Path
from typing import Annotated

from mcp.server.mcpserver import Elicit, Resolve
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, ConfigDict, Field, create_model, field_validator

from core import ProjectSchema, generation_candidates, load_project_schema

from ._common import _remove_elicitation_metadata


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


def supplied_target(target: str | None, options: list[str]) -> str | None:
    """Return the option named by generate's target, or None when it was not supplied.

    The name is trimmed; a blank name counts as not supplied. An exact match
    wins; otherwise a single case-insensitive match is accepted. A supplied name
    that matches no option raises a tool error listing the options.
    """
    raw = target.strip() if target else ""
    if not raw:
        return None
    if raw in options:
        return raw
    matches = [option for option in options if option.casefold() == raw.casefold()]
    if len(matches) == 1:
        return matches[0]
    raise ToolError(
        f"target {raw!r} is not a generation target; choose one of: {', '.join(options)}."
    )


def resolve_project_schema(project_root: str) -> ProjectSchema:
    """Load and validate .polymock/schema.json before any generation question.

    project_root is already validated and absolute (see resolve_generation_target).
    """
    try:
        return load_project_schema(Path(project_root))
    except ValueError as error:
        raise ToolError(str(error)) from error


def resolve_generation_target(
    project_root: str,
    project_schema: Annotated[ProjectSchema, Resolve(resolve_project_schema)],
    target: str | None = None,
) -> GenerationTargetInput | Elicit[GenerationTargetInput]:
    """Validate the inputs, then honor generate's target or ask the user for one.

    Options are the generation_candidates() labels from schema.json: targets with
    at least one create procedure, qualified as <database>.<target> only when the
    name repeats across databases. project_root is already validated and
    absolute: generate's argument type runs validate_project_root before any
    resolver. target is generate's optional argument, received by name.
    """
    options = [candidate.label for candidate in generation_candidates(project_schema)]
    if not options:
        raise ToolError("No target in .polymock/schema.json has a create procedure.")

    chosen = supplied_target(target, options)
    if chosen is not None:
        return GenerationTargetInput(target=chosen)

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
        f"{project_root}",
        choice_model,
    )
