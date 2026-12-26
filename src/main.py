"""Start Polymock's local MCP server over STDIO."""

import sys

from mcp_integration import PolymockMCPServer


def main() -> None:
    """Serve MCP requests."""
    server = PolymockMCPServer()
    print(
        "Starting Polymock MCP server over STDIO. Press Ctrl+C to stop.",
        file=sys.stderr,
        flush=True,
    )
    server.run()


if __name__ == "__main__":
    main()
