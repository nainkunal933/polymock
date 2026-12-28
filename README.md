<h1 align="center">
  <img src="assets/icon.svg" alt="" width="128" height="128"><br>
  PolyMock
</h1>

<p align="center">
  <a href="#claude-code"><img alt="Claude Code plugin" src="https://img.shields.io/badge/Claude_Code-plugin-D97757"></a>
  <a href="#codex"><img alt="Codex plugin" src="https://img.shields.io/badge/Codex-plugin-111111"></a>
  <a href="https://github.com/nainkunal933/polymock/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/nainkunal933/polymock"></a>
  <a href="LICENSE.txt"><img alt="MIT license" src="https://img.shields.io/github/license/nainkunal933/polymock"></a>
</p>

PolyMock is a local MCP server that generates and populates sandbox data through
your AI agent.

## Install

Before installing either plugin,
[install uv](https://docs.astral.sh/uv/getting-started/installation/) 0.12.23 or
newer. The plugins use it to run PolyMock. To check your version, run `uv --version`.

### Claude Code

Run this in Claude Code v2.1.275 or later:

```text
/plugin install polymock --marketplace nainkunal933/polymock
```

Confirm the marketplace when prompted, then choose an install scope.

### Codex

Run these commands in your terminal:

```sh
codex plugin marketplace add nainkunal933/polymock
codex plugin add polymock@polymock-marketplace
```

Start a new local Codex session in the project you want to use with PolyMock.

## MCP tools

- `analyze`: inventories project files and provides schema analysis instructions
  for the host agent.
- `generate`: creates synthetic CSV data from SQL Server creation procedures.
- `populate`: executes a generate run's population SQL in a selected Docker container.

<p align="center">
  <a href="https://polymock.dev/demo/"><img src="assets/workflow.svg" alt="Your agent runs analyze to map the schema, generate to create CSV data and SQL, then populate to load it into a SQL Server Docker container." width="960"></a>
</p>

See it in action in the [interactive demo](https://polymock.dev/demo/).

Generated project files are stored in `.polymock/`. Docker must be installed and
running Linux containers for population. See [examples](examples/README.md) for
sample databases.

## Other MCP hosts

For Claude Code and Codex, use the plugins above. For other hosts, use the
executable, which needs neither Python nor uv. The host must support elicitation,
which PolyMock uses to ask for the project folder and Docker container.

1. Download the archive for your platform from
   [Releases](https://github.com/nainkunal933/polymock/releases/latest) and extract it.
2. On macOS, clear the download flag so the system does not block the executable:

   ```sh
   xattr -d com.apple.quarantine /path/to/polymock
   ```

3. Set the command in your host's MCP configuration to the absolute path of
   `polymock` (`polymock.exe` on Windows), with no arguments. The host starts it
   for you.

PolyMock runs over STDIO and needs no model-provider API key; the host handles
model authentication.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for native builds and the release process.
