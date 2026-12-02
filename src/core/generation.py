"""Generation orchestration and prompts for the MCP server."""

import csv
import logging
from pathlib import Path

from faker import Faker

from .generation_strategies.sqlserver_generation import (
    open_csv,
    read_procedure_signature,
    value_generator,
)
from .schema_file import GenerationCandidate
from .schemas import SandboxContext

logger = logging.getLogger(__name__)


def build_generation_prompt(context: SandboxContext) -> str:
    """Build a provider-neutral prompt from validated sandbox context."""
    details = "\n".join(
        f"- {key}: {value}"
        for key, value in sorted(context.values.items())
    )
    if not details:
        details = "- No additional context was provided."

    return (
        "Generate the data required for a sandbox with this objective:\n"
        f"{context.objective}\n\n"
        "Additional context:\n"
        f"{details}"
    )


def generate_data(
    candidates: dict[str, GenerationCandidate],
    targets: list[tuple[str, str]],
    procedure_files: list[Path],
    record_count: int,
    output_dir: Path,
) -> list[Path]:
    """Stream exactly record_count rows per procedure, removing output on failure.

    Targets are generated one by one in the given (database, name) order, parents
    first. Each target's schema.json create procedures are matched by filename
    to procedure_files, the staged copies. Targets without create procedures are
    skipped, and a procedure shared by several targets is generated once, for
    the first. Headers are input parameter names without @, in declaration order. Each
    procedure produces a separate <procedure stem>.csv in output_dir, the run
    folder created by the caller. Values honor
    supported parameter types and dimensions; table constraints and application
    rules, including foreign-key existence and password-hash formats, are not
    inferred. Password fields contain synthetic SHA-256 placeholder hashes.
    """
    if type(record_count) is not int or record_count < 1:
        raise ValueError("Record count must be a positive whole number.")
    if not procedure_files:
        raise ValueError("No creation procedure is available to generate CSV data.")
    fake = Faker("en_US")
    schema_targets = {
        (candidate.database.database, candidate.name): candidate.target
        for candidate in candidates.values()
    }
    staged = {procedure.name: procedure for procedure in procedure_files}
    plans = []
    planned: set[Path] = set()
    for target in targets:
        schema_target = schema_targets.get(target)
        if schema_target is None:
            continue
        for source_path in schema_target.create_procedures:
            procedure = staged.get(Path(source_path).name)
            if procedure is None:
                raise ValueError(f"No staged procedure for {source_path}.")
            if procedure in planned:
                continue
            planned.add(procedure)
            _, parameters = read_procedure_signature(procedure)
            parameters = [parameter for parameter in parameters if not parameter.is_output]
            generators = [
                value_generator(parameter, fake, record_count) for parameter in parameters
            ]
            plans.append((target, procedure, parameters, generators))
    outputs = []
    try:
        for (database, name), procedure, parameters, generators in plans:
            logger.info(
                "Generating %d rows for %s.%s from %s",
                record_count, database, name, procedure.name,
            )
            destination, stream = open_csv(procedure, output_dir)
            outputs.append(destination)
            with stream:
                writer = csv.writer(stream)
                writer.writerow([parameter.name for parameter in parameters])
                for row_number in range(1, record_count + 1):
                    writer.writerow([generate(row_number) for generate in generators])
        return outputs
    except Exception:
        for output in outputs:
            output.unlink(missing_ok=True)
        raise
