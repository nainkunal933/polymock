"""Record count elicitation models and resolvers."""

from typing import Annotated, Literal

from mcp.server.mcpserver import Elicit, Resolve
from pydantic import BaseModel, ConfigDict, Field

from ._common import _remove_elicitation_metadata
from .target import GenerationTargetInput, resolve_generation_target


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


def request_record_count_choice(
    resolved_target: Annotated[GenerationTargetInput, Resolve(resolve_generation_target)],
    record_count: int | None = None,
) -> RecordCountChoice | None | Elicit[RecordCountChoice]:
    """Offer record-count choices after target selection, unless record_count is set.

    record_count is generate's optional argument, received by name and already
    validated as a positive whole number.
    """
    if record_count is not None:
        return None
    return Elicit(
        f"How many records would you like to create for {resolved_target.target}? "
        "Choose 10, 50, 100, or Custom to enter another positive whole number.",
        RecordCountChoice,
    )


def resolve_record_count(
    choice: Annotated[RecordCountChoice | None, Resolve(request_record_count_choice)],
    record_count: int | None = None,
) -> RecordCountInput | Elicit[RecordCountInput]:
    """Honor generate's record_count, resolve a preset, or ask for a custom count."""
    if record_count is not None:
        return RecordCountInput(record_count=record_count)
    if choice is None or choice.choice == "Custom":
        return Elicit(
            "How many records would you like to create? Enter a positive whole number.",
            RecordCountInput,
        )
    return RecordCountInput(record_count=int(choice.choice))
