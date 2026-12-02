"""Buffered run logs written to a file when a run ends."""

from datetime import datetime, timezone
from pathlib import Path


class RunLog:
    """Collect timestamped INFO and ERROR lines in memory for one run."""

    __slots__ = ("_lines",)

    def __init__(self) -> None:
        self._lines: list[str] = []

    def info(self, message: str) -> None:
        """Buffer an INFO line."""
        self._add("INFO", message)

    def error(self, message: str) -> None:
        """Buffer an ERROR line."""
        self._add("ERROR", message)

    def write(self, path: Path) -> None:
        """Write the buffered lines to path, one per line, replacing the file."""
        path.write_text("".join(f"{line}\n" for line in self._lines), encoding="utf-8")

    def _add(self, level: str, message: str) -> None:
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self._lines.append(f"{timestamp} {level} {message}")
