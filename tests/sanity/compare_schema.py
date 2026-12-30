"""Compare a schema.json written during analysis with the saved one.

Usage: compare_schema.py ACTUAL EXPECTED

Only the facts generate relies on are compared: databases, targets, create
procedures, primary keys, and foreign keys. Order, formatting, and descriptive
values such as the engine are ignored, because they can differ between models.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from core import ProjectSchema


def load_facts(path: str) -> dict[str, dict[str, object]]:
    """Return the comparable facts for each target, keyed by <database>.<target>."""
    schema = ProjectSchema.model_validate_json(Path(path).read_text(encoding="utf-8-sig"))
    return {
        f"{database.database}.{name}": {
            "create_procedures": sorted(target.create_procedures),
            "primary_key": target.primary_key,
            "foreign_keys": sorted(
                (
                    key.model_dump(exclude={"nullable", "declared"})
                    for key in target.foreign_keys
                ),
                key=str,
            ),
        }
        for database in schema.databases
        for name, target in database.targets.items()
    }


def main() -> int:
    actual_path, expected_path = sys.argv[1:]
    expected = load_facts(expected_path)
    try:
        actual = load_facts(actual_path)
    except (OSError, ValueError) as error:
        print(f"::error::Cannot use {actual_path}: {error}")
        return 1

    failed = False
    for name in sorted(expected.keys() | actual.keys()):
        if name not in actual:
            problem = "is missing"
        elif name not in expected:
            problem = "is not in the saved schema"
        else:
            problem = "; ".join(
                f"{fact}: expected {expected[name][fact]}, found {actual[name][fact]}"
                for fact in expected[name]
                if expected[name][fact] != actual[name][fact]
            )
        if problem:
            failed = True
            print(f"::error::{name} {problem}")
        else:
            print(f"ok {name}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
