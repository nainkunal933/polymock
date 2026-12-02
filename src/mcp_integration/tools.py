"""Tools exposed by the Polymock MCP server."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from mcp.server.mcpserver import Resolve
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import AfterValidator, Field

from core import (
    ProjectSchema,
    RunLog,
    build_schema_analysis_prompt,
    create_file_inventory,
    create_population_sql,
    execute_population_sql,
    generate_data,
    generation_candidates,
    ordered_procedure_paths,
    ordered_targets,
    stage_procedure_files,
    validate_project_root,
)

from mcp_integration.elicitation import (
    DockerChoiceInput,
    GenerationTargetInput,
    ProjectRootInput,
    RecordCountInput,
    request_docker_container,
    request_docker_context,
    resolve_generation_target,
    resolve_project_root,
    resolve_project_schema,
    resolve_record_count,
)


def analyze(
    resolved_root: Annotated[ProjectRootInput, Resolve(resolve_project_root)],
) -> dict[str, object]:
    """Inventory the project and return instructions for writing its schema files.

    Takes no arguments; the user chooses the project folder. Follow the returned
    prompt to write .polymock/schema.md and .polymock/schema.json, then pass the
    returned project_root to generate. Returns project_root, inventory_csv_path,
    file_count, and prompt.
    """
    project_root = Path(resolved_root.project_root)
    (project_root / ".polymock").mkdir(exist_ok=True)
    inventory_csv_path, file_count = create_file_inventory(project_root)
    return {
        "project_root": resolved_root.project_root,
        "inventory_csv_path": str(inventory_csv_path),
        "file_count": file_count,
        "prompt": build_schema_analysis_prompt(
            resolved_root.project_root,
            str(inventory_csv_path),
        ),
    }


def generate(
    project_root: Annotated[str, AfterValidator(validate_project_root)],
    project_schema: Annotated[ProjectSchema, Resolve(resolve_project_schema)],
    resolved_target: Annotated[GenerationTargetInput, Resolve(resolve_generation_target)],
    resolved_record_count: Annotated[RecordCountInput, Resolve(resolve_record_count)],
    target: Annotated[str | None, Field(description="Exact target name the user asked for, e.g. dbo.User. Omit if not stated.")] = None,
    record_count: Annotated[int | None, Field(ge=1, description="Number of records the user asked for. Omit if not stated.")] = None,
) -> dict[str, object]:
    """Generate synthetic CSV data for one target defined in .polymock/schema.json.

    Pass the project_root returned by analyze. Pass target and record_count when
    the user states them; omit either and the user is asked. Target names come
    from schema.json, written <database>.<target> (e.g. "Blog.dbo.User") only
    when a name exists in several databases; an unknown name fails and lists the
    valid targets. If schema.json is missing or invalid, run analyze again.

    Writes the CSVs, numbered population SQL scripts, and logs.txt into a new run
    folder. Returns project_root, target, procedure_paths, record_count, and
    run_dir; pass run_dir to populate. No database commands are executed.
    """
    candidates = {
        candidate.label: candidate for candidate in generation_candidates(project_schema)
    }
    candidate = candidates[resolved_target.target]
    generate_dir = (Path(project_root) / ".polymock" / "generate").resolve()
    log = RunLog()
    run_dir = None
    try:
        if not generate_dir.is_relative_to(Path(project_root)):
            raise ValueError("The generate directory must be inside the project root.")
        if generate_dir.exists() and not generate_dir.is_dir():
            raise ValueError("The generate directory path is not a directory.")
        generate_dir.mkdir(parents=True, exist_ok=True)
        run_name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_dir = generate_dir / run_name
        index = 2
        while True:
            try:
                run_dir.mkdir()
                break
            except FileExistsError:
                run_dir = generate_dir / f"{run_name}_{index}"
                index += 1
        log.info(
            f"Target {resolved_target.target}, "
            f"record count {resolved_record_count.record_count}"
        )
        targets = ordered_targets(
            project_schema, candidate.database.database, candidate.name
        )
        log.info(
            "Targets in order: "
            + ", ".join(f"{database}.{name}" for database, name in targets)
        )
        procedure_paths = ordered_procedure_paths(project_schema, targets)
        staged_procedures = stage_procedure_files(
            Path(project_root), procedure_paths, generate_dir
        )
        log.info(
            "Staged procedures: " + ", ".join(path.name for path in staged_procedures)
        )
        generated_data = generate_data(
            candidates,
            targets,
            staged_procedures,
            resolved_record_count.record_count,
            run_dir,
            log,
        )
        staged = {path.stem: path for path in staged_procedures}
        create_population_sql(
            [staged[path.stem] for path in generated_data], generated_data, run_dir
        )
    except (OSError, ValueError) as error:
        raise ToolError(str(error)) from error
    finally:
        if run_dir is not None:
            log.write(run_dir / "logs.txt")
    return {
        "project_root": project_root,
        "target": resolved_target.target,
        "procedure_paths": procedure_paths,
        "record_count": resolved_record_count.record_count,
        "run_dir": str(run_dir),
    }


def populate(
    project_root: Annotated[str, AfterValidator(validate_project_root)],
    run_dir: Annotated[str, Field(description="The run_dir returned by generate.")],
    target: Annotated[str, Field(description="Target database name, from verified schema information or user input.")],
    docker_context: Annotated[DockerChoiceInput, Resolve(request_docker_context)],
    container: Annotated[DockerChoiceInput, Resolve(request_docker_container)],
) -> dict[str, object]:
    """Insert a generate run's records into a SQL Server database in Docker.

    Pass project_root and run_dir from generate, and target, the database name.
    This tool writes records to the database. The user is asked for the Docker
    context and then a running container. Returns run_dir, docker_context,
    container_name, database, sql_files, and status="executed" once every script
    succeeds; failures raise a tool error.
    """
    try:
        if not target.strip():
            raise ValueError("The target database name is required.")
        generate_dir = (Path(project_root) / ".polymock" / "generate").resolve()
        run_path = Path(run_dir).resolve(strict=True)
        if run_path.parent != generate_dir or not run_path.is_dir():
            raise ValueError("run_dir must be a run folder inside .polymock/generate.")
        sql_files = sorted(run_path.glob("*_Populate.sql"))
        if not sql_files:
            raise ValueError(f"No population scripts found in {run_path}.")
        for sql_file in sql_files:
            execute_population_sql(sql_file, docker_context.choice, container.choice, target)
    except (OSError, ValueError) as error:
        raise ToolError(str(error)) from error
    return {
        "run_dir": str(run_path),
        "docker_context": docker_context.choice,
        "container_name": container.choice,
        "database": target,
        "sql_files": [str(path) for path in sql_files],
        "status": "executed",
    }
