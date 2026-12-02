"""Resolve foreign-key values from parent CSVs generated earlier in the run."""

from collections.abc import Callable
import csv
from pathlib import Path

from faker import Faker

from .schema_file import Target


def foreign_key_columns(
    schema_target: Target,
    target: tuple[str, str],
    schema_targets: dict[tuple[str, str], Target],
    output_dir: Path,
) -> dict[str, tuple[Path, str]]:
    """Map the target's foreign-key parameter names to (parent CSV, parent column).

    Names come from each foreign key's parameters, or its columns when null, and
    are lowercased. The parent CSV is that of the parent's first create
    procedure in output_dir. Self-references and parents missing from
    schema_targets (no create procedures) are left out.
    """
    columns: dict[str, tuple[Path, str]] = {}
    for foreign_key in schema_target.foreign_keys:
        parent_key = (foreign_key.references_database, foreign_key.references)
        parent = schema_targets.get(parent_key)
        if parent is None or parent_key == target:
            continue
        parent_csv = output_dir / f"{Path(parent.create_procedures[0]).stem}.csv"
        names = foreign_key.parameters or foreign_key.columns
        for name, column in zip(names, foreign_key.referenced_columns):
            columns[name.lower()] = (parent_csv, column)
    return columns


def foreign_key_resolver(parent_csv: Path, column: str, fake: Faker) -> Callable[[int], str]:
    """Return a generator that picks random values of column from parent_csv.

    The parent CSV is read on first use, after the parent's rows are written.
    A missing file, a missing column, or a CSV without rows raises an error.
    """
    values: list[str] = []

    def value(row_number: int) -> str:
        if not values:
            with parent_csv.open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                if column not in (reader.fieldnames or []):
                    raise ValueError(f"{parent_csv.name} has no {column} column.")
                values.extend(row[column] for row in reader)
            if not values:
                raise ValueError(f"{parent_csv.name} has no rows to reference.")
        return fake.random.choice(values)

    return value
