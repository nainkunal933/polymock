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

    Returns project_root, target, procedure_paths, staged_procedures, record_count,
    and generated_data; pass staged_procedures and generated_data to populate. No
    database commands are executed.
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
    except (OSError, ValueError) as error:
        raise ToolError(str(error)) from error
    finally:
        if run_dir is not None:
            log.write(run_dir / "logs.txt")
    return {
        "project_root": project_root,
        "target": resolved_target.target,
        "procedure_paths": procedure_paths,
        "staged_procedures": [str(path) for path in staged_procedures],
        "record_count": resolved_record_count.record_count,
        "generated_data": [str(path) for path in generated_data],
    }


def populate(
    project_root: str,
    generated_data: list[str],
    staged_procedures: list[str],
    database: str,
    docker_context: Annotated[DockerChoiceInput, Resolve(request_docker_context)],
    container: Annotated[DockerChoiceInput, Resolve(request_docker_container)],
) -> dict[str, object]:
    """Generate population SQL and execute it against the selected Docker container.

    Supply project_root from analyze and generated_data and staged_procedures from generate.
    Supply the target database name explicitly, using verified schema information
    or user input. This tool writes records to that database.
    Keep both lists in matching order, with one CSV per copied Create procedure.
    Python creates the output folder, lists Docker contexts, and asks the user
    which environment contains the container. Then it lists running containers
    only in that context and asks the user to select a container name.
    After selection, Python writes one SQL file per pair in .polymock/populate.
    The file includes the copied definition and a new parameterless procedure
    calling it once per CSV record. Names use the copied filename stem and actual
    CSV row count: User_Create_Populate_50.sql. A matching count replaces that
    script; a different count creates another file. CSV text is escaped and
    converted by SQL Server to the source procedure's declared parameter types.
    Then execute each file with docker exec and sqlcmd in the selected context
    and container, applying the definitions and invoking the generated population
    procedure. Authentication uses the container's SQLCMDPASSWORD or
    MSSQL_SA_PASSWORD for the sa login. Docker's active context is unchanged.
    Return populate_path, docker_context, container_name, database, sql_files, and
    status="executed" only after all scripts execute successfully. Execution
    failures raise a tool error; generated SQL files remain available.
    """
    root = ProjectRootInput(project_root=project_root).project_root
    populate_path = Path(root) / ".polymock" / "populate"
    try:
        if not database.strip():
            raise ValueError("The target database name is required.")
        sql_files = create_population_sql(Path(root), staged_procedures, generated_data)
        for sql_file in sql_files:
            execute_population_sql(sql_file, docker_context.choice, container.choice, database)
    except (OSError, ValueError) as error:
        raise ToolError(str(error)) from error
    return {
        "populate_path": str(populate_path),
        "docker_context": docker_context.choice,
        "container_name": container.choice,
        "database": database,
        "sql_files": [str(path) for path in sql_files],
        "status": "executed",
    }
