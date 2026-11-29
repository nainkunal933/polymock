"""Tools exposed by the Polymock MCP server."""

from pathlib import Path
from typing import Annotated

from mcp.server.mcpserver import Resolve
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import AfterValidator, Field

from core import (
    build_schema_analysis_prompt,
    create_file_inventory,
    create_population_sql,
    execute_population_sql,
    generate_csv_files,
    validate_project_root,
)

from .elicitation import (
    DockerChoiceInput,
    PreparedGeneration,
    ProjectRootInput,
    RecordCountInput,
    request_docker_container,
    request_docker_context,
    resolve_generation_target,
    resolve_project_root,
    resolve_record_count,
)


def analyze(
    resolved_root: Annotated[ProjectRootInput, Resolve(resolve_project_root)],
) -> dict[str, object]:
    """Choose a project root, create .polymock, and inventory non ignored files.

    Takes no arguments. Return project_root, inventory_csv_path, file_count, and
    a prompt.
    The host agent should execute the returned prompt to inspect candidate files
    and create .polymock/schema.md relative to the project root, detailing
    create/insert interfaces in Population and listing other procedures briefly
    under Procedure references. Database metadata records data models, engines,
    and source-declared database names without selecting a target database.
    The prompt also has the agent write .polymock/schema.json, a machine-readable
    companion (targets, create procedures, keys, and relationships) that must
    validate against the JSON Schema included in the prompt.
    The bundled .schemaignore excludes matching files and prunes directories.
    Eligibility marks schema candidates by extension; file contents are not scanned.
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
    target_procedures: dict[str, list[str]],
    generation_target: Annotated[PreparedGeneration, Resolve(resolve_generation_target)],
    resolved_record_count: Annotated[RecordCountInput, Resolve(resolve_record_count)],
    target: Annotated[str | None, Field(description="Exact target name the user asked for, e.g. dbo.User. Omit if not stated.")] = None,
    record_count: Annotated[int | None, Field(ge=1, description="Number of records the user asked for. Omit if not stated.")] = None,
) -> dict[str, object]:
    """Select a target, stage creation procedures, and resolve a record count.

    Before calling, use the project_root returned by analyze. Read Database
    metadata and Structure in .polymock/schema.md for the actual table or
    collection names, preserving qualified names and excluding descriptive
    headings. Generation uses SQL Server procedures.
    Read Population to identify each target's existing
    create/insert procedure source files. Supply target_procedures as a mapping
    from those exact target names to root-relative source paths; use an empty list
    when no creation procedures exist. Targets are the names that map to at least
    one procedure. If the user's request names one, pass that exact target name as
    target (e.g. "dbo.User" for "the user table") and the target question is
    skipped; a name that matches no target fails without asking. Otherwise the
    user chooses the target. Exclude read/update/delete procedures,
    including any detailed in older schema.md files. Procedure references are
    guidance only. Do not include schema definitions or application methods.
    If schema.md is missing, request analyze instead of inventing options or paths.

    After selection, Python copies only the selected target's mapped creation
    files into .polymock/generate, preserving filenames and contents. Existing
    staged files are not deleted. Identical copies are reused; missing sources
    and filename/content conflicts fail without replacing existing files.
    If the user has already stated how many records to create, pass it as
    record_count (a positive whole number, e.g. 10) and the count question is
    skipped; an invalid value fails without asking. Otherwise, once
    copying succeeds, ask how many records to create: 10, 50, 100, or Custom.
    Custom requests a positive whole number with no upper limit. Decline/cancel
    aborts completion without a default count; already copied files remain.
    Return project_root, target, copied_files (destination
    paths, including reused copies), integer record_count, and csv_files.
    After count acceptance, Python uses Faker to generate that many data rows per
    copied SQL Server Create procedure. CSV columns follow input parameter names
    and datatypes, excluding output parameters. Files are written beside the
    copied procedures as <procedure filename stem>.csv; existing CSVs are preserved
    by adding a numeric suffix. Unsupported types fail rather than guessing.
    No database commands are executed and no prompt is returned.
    """
    try:
        csv_files = generate_csv_files(
            [Path(path) for path in generation_target.copied_files],
            resolved_record_count.record_count,
        )
    except (OSError, ValueError) as error:
        raise ToolError(str(error)) from error
    return {
        "project_root": project_root,
        "target": generation_target.target,
        "copied_files": list(generation_target.copied_files),
        "record_count": resolved_record_count.record_count,
        "csv_files": [str(path) for path in csv_files],
    }


def populate(
    project_root: str,
    csv_files: list[str],
    copied_files: list[str],
    database: str,
    docker_context: Annotated[DockerChoiceInput, Resolve(request_docker_context)],
    container: Annotated[DockerChoiceInput, Resolve(request_docker_container)],
) -> dict[str, object]:
    """Generate population SQL and execute it against the selected Docker container.

    Supply project_root from analyze and csv_files and copied_files from generate.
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
        sql_files = create_population_sql(Path(root), copied_files, csv_files)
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
