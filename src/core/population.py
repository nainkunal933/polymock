"""Build and execute population procedures from staged Create procedures and CSVs."""

import csv
from pathlib import Path
import re
import subprocess

from .generation_strategies.sqlserver_generation import (
    read_procedure_names,
    read_procedure_signature,
)


def create_population_sql(
    procedure_files: list[Path], csv_files: list[Path], output_dir: Path,
) -> list[Path]:
    """Write NN_<procedure stem>_Populate.sql into output_dir for each pair, in order.

    Pairs are numbered from 01 in the given order (parents first), so sorting the
    files by name gives their execution order. Each script contains the staged
    procedure definition and a new, parameterless population procedure named
    <procedure>_Populate with one EXEC per CSV record. Values are escaped Unicode
    literals; SQL Server converts them to the procedure's declared input types,
    and output parameters receive NULL. Existing files are never replaced.
    """
    width = max(2, len(str(len(procedure_files))))
    sql_files = []
    pairs = zip(procedure_files, csv_files, strict=True)
    for index, (procedure, data_file) in enumerate(pairs, start=1):
        name, all_parameters = read_procedure_signature(procedure)
        parameters = [parameter for parameter in all_parameters if not parameter.is_output]
        population_name = (
            name[:-1] + "_Populate]" if name.endswith("]") else name + "_Populate"
        )
        destination = output_dir / f"{index:0{width}d}_{procedure.stem}_Populate.sql"
        with (
            data_file.open(encoding="utf-8", newline="") as data,
            destination.open("x", encoding="utf-8", newline="\n") as stream,
        ):
            sql_files.append(destination)
            reader = csv.reader(data, strict=True)
            header = next(reader)
            columns = [header.index(parameter.name) for parameter in parameters]
            stream.write(procedure.read_text(encoding="utf-8-sig").rstrip() + "\nGO\n\n")
            stream.write(
                f"CREATE OR ALTER PROCEDURE {population_name}\nAS\nBEGIN\n"
                "    SET NOCOUNT ON;\n    SET XACT_ABORT ON;\n\n"
            )
            for row in reader:
                arguments = []
                for parameter, column in zip(parameters, columns, strict=True):
                    value = row[column].replace("'", "''")
                    arguments.append(f"        @{parameter.name} = N'{value}'")
                arguments.extend(
                    f"        @{parameter.name} = NULL"
                    for parameter in all_parameters if parameter.is_output
                )
                stream.write(f"    EXEC {name}\n" + ",\n".join(arguments) + ";\n\n")
            stream.write("END;\nGO\n")
    return sql_files


def execute_population_sql(
    sql_file: Path,
    docker_context: str,
    container_name: str,
    database: str,
    procedure_name: str | None = None,
    *,
    username: str = "sa",
    timeout: int = 300,
) -> str:
    """Apply a generated SQL file and invoke its population procedure in Docker.

    Pass the elicited context and container name, the target database, and
    optionally the procedure's actual name, e.g. [dbo].[User_Create_Populate_50].
    Otherwise invoke the last procedure declared in the generated SQL file.
    This requires a Linux SQL Server container with /opt/mssql-tools18/bin/sqlcmd.
    Authentication uses SQLCMDPASSWORD or MSSQL_SA_PASSWORD inside the container;
    passwords are never passed in command arguments. SQL is streamed over stdin,
    followed by EXEC for the supplied procedure. Return captured sqlcmd output;
    Docker/SQL failures or timeouts raise ValueError. Calling this writes data.
    """
    if any(not value.strip() for value in (
        docker_context, container_name, database, username,
    )):
        raise ValueError("Docker context, container, database, and username are required.")
    source = Path(sql_file).resolve(strict=True)
    if not source.is_file() or source.suffix.lower() != ".sql":
        raise ValueError("Population execution requires a SQL file.")
    script = source.read_text(encoding="utf-8-sig")
    if procedure_name is None:
        names = read_procedure_names(script)
        if not names:
            raise ValueError("No population procedure found in the generated SQL file.")
        procedure_name = names[-1]
    identifier = r"(?:\[(?:[^\]]|\]\])+\]|[A-Za-z_]\w*)"
    if re.fullmatch(rf"{identifier}(?:\s*\.\s*{identifier})?", procedure_name) is None:
        raise ValueError("Supply a procedure name, optionally qualified with its schema.")
    script += f"\nGO\nEXEC {procedure_name};\nGO\n"
    command = [
        "docker", "--context", docker_context, "exec", "-i", container_name,
        "/bin/sh", "-c",
        'set -eu; '
        'export SQLCMDPASSWORD="${SQLCMDPASSWORD:-${MSSQL_SA_PASSWORD:?'
        'Set SQLCMDPASSWORD or MSSQL_SA_PASSWORD in the container.}}"; '
        'exec /opt/mssql-tools18/bin/sqlcmd -S localhost -U "$1" -d "$2" -C -b -r 1 -x',
        "polymock-populate", username, database,
    ]
    try:
        result = subprocess.run(
            command, input=script, capture_output=True, encoding="utf-8",
            check=True, timeout=timeout,
        )
    except FileNotFoundError as error:
        raise ValueError("Docker CLI is not installed or is not on PATH.") from error
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"Population execution timed out after {timeout} seconds.") from error
    except subprocess.CalledProcessError as error:
        raise ValueError(f"Population execution failed: {error.stderr.strip()}") from error
    return result.stdout
