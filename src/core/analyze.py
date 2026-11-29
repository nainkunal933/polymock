"""Schema analysis prompt for the MCP analyze tool."""

from importlib.resources import files
import json

from .schema_file import project_schema_json_schema
from .schemas import DataModel


def build_schema_analysis_prompt(
    project_root: str,
    inventory_csv_path: str,
) -> str:
    """Render schema analysis instructions for the host agent to execute."""
    template = (
        files("core")
        .joinpath("prompts", "schema_analysis.md")
        .read_text(encoding="utf-8")
    )
    descriptions = {
        DataModel.RELATIONAL: "Tables with rows, columns, and declared keys or relationships.",
        DataModel.DOCUMENT: "Documents with fields, nested objects, and arrays.",
        DataModel.KEY_VALUE: "Keys mapped to values treated as opaque by the data model.",
        DataModel.GRAPH: "Entities and relationships represented as nodes and edges.",
        DataModel.WIDE_COLUMN: "Rows with variable columns organized into column families.",
        DataModel.VECTOR: "Embeddings organized for vector similarity search.",
        DataModel.TIME_SERIES: "Time-indexed observations organized for time-range queries.",
    }
    return template.format(
        project_root=project_root,
        inventory_csv_path=inventory_csv_path,
        data_models="\n".join(
            f"- `{model.value}`: {descriptions[model]}" for model in DataModel
        ),
        schema_file_json_schema=json.dumps(project_schema_json_schema(), indent=2),
    )
