# Agent guide for PolyMock

This file applies to the entire repository. Keep it aligned with the code.

## Project and architecture

PolyMock is a local MCP server for preparing sandbox data.
Python 3.12 is selected by `src/.python-version`; `src/pyproject.toml` requires
Python 3.12 or newer and uv 0.12.23 or newer.

`src/` is also the plugin folder: Claude Code and Codex install only its contents.
The root `.claude-plugin/marketplace.json` (Claude Code) and
`.agents/plugins/marketplace.json` (Codex) point to it. Keep everything
the server needs at runtime inside `src/`, including the manifests,
`pyproject.toml`, `uv.lock`, and `LICENSE.txt` (a copy of the root file; keep them
identical). Files elsewhere are not part of an installed plugin.
Claude Code reads `src/.claude-plugin/plugin.json`. Codex reads the portable Agent
Plugins files: `src/plugin.json` for metadata and `src/mcp.json` for the launch
command. Codex expands `${PLUGIN_ROOT}` in `mcp.json` but not in the older
`.codex-plugin/plugin.json` format, so do not reintroduce that file.

- `src/main.py` starts the MCP server directly.
  There is no interactive CLI or subcommand parser.
- `src/core/` owns shared context validation, domain models, file inventory, and
  generation prompts. Put reusable business logic here rather than in entry points.
- `src/mcp_integration/` owns MCP tool registration, tool wrappers, and project-root
  elicitation. Keep MCP-specific dependencies and behavior in this layer.
- `src/models/` contains unused adapter contracts and placeholder provider
  implementations. The MCP host manages agent conversations; PolyMock does not
  provide its own agent runtime.
- `examples/blog/msql/` contains a SQL Server example with table definitions, stored
  procedures, and Docker setup. `entrypoint.sh` waits for SQL Server, then runs
  `init.sql` with sqlcmd to create the Blog database and missing
  tables in foreign key order on startup. Initialization failures stop the
  container; existing tables and data are preserved. See `examples/README.md`
  for its commands.
- `examples/shopping_cart/` contains a MongoDB example with JSON schema files.
  Its entrypoint waits for MongoDB, then runs `data/create_collections.py` to create
  collections or update validators. Setup failures stop the container; existing
  data is preserved. It is an independent, non-packaged uv project with its own
  `pyproject.toml`, `uv.lock`, and local `.venv`. From `examples/shopping_cart`, run
  `uv sync --locked` to install dependencies, then
  `uv run --locked data/create_collections.py` to initialize a running MongoDB
  instance. Docker installs the same locked dependencies; Python and PyMongo are
  bundled in the image.
- `tests/sanity/blog/project/` is the project used by the **Sanity tests** workflow. It
  is a copy of `examples/blog/msql`, so example edits cannot break the tests.
  `.github/scripts/compare_schema.py` compares the `schema.json` written in that test with
  the reviewed `tests/sanity/blog/schema/schema.json`. It ignores order and descriptive
  values. Never compare `schema.md`, whose wording varies between models.

## Development commands

Run these from the repository root. Use the project's environment; when IDE
interpreter tools are available, check the configured interpreter before invoking
Python tooling. Dependencies and versions are defined in
`src/pyproject.toml` and `src/uv.lock`. Keep both consistent when intentionally changing dependencies.

```sh
uv sync --directory src --locked
uv run --project src --locked src/main.py
```

Running `src/main.py` starts the long-running STDIO MCP server without arguments.
Exercise it with an MCP client rather than expecting it to exit unaided; initialize
a session and list its tools for an unattended smoke check.

To build and check the standalone executable:

```sh
uv sync --directory src --locked --group build
uv pip check --directory src
uv run --project src --locked --group build scripts/build.py
```

The executable is `dist/polymock` on Linux/macOS and `dist/polymock.exe` on
Windows. The executable starts the MCP server directly without arguments. The
build script accepts `--output-dir PATH`. Keep path handling and packaging portable
across platforms. Windows builds embed `assets/icon.ico`; `assets/icon.svg` is the
icon source, and `src/assets/icon.png` is a 512px render of it.

## Inventory and MCP contracts

- `create_file_inventory()` in `src/core/inventory.py` returns a persistent
  temporary CSV path and file count. Completed output belongs to the caller;
  incomplete output is removed on failure.
- Keep CSV columns `filename,eligible,path`, lowercase `true`/`false`, and paths
  relative to the project root using forward slashes. Counts include every
  inventoried file, including ineligible files.
- Eligibility is a broad candidate filter using `Path.suffix.lower()` and the
  centralized `_SCHEMA_CANDIDATE_EXTENSIONS` allowlist. It does not read contents
  or confirm that a file contains a schema. Ordinary source files, documents, and
  stored procedures can qualify. Unsupported and extensionless files remain false.
- Preserve stable traversal order, avoidance of directory symlinks and junctions,
  and exclusion of the current inventory's output directory.
- `analyze` takes no arguments. It resolves the project root through elicitation,
  creates `.polymock/`, and returns the project root, inventory path, count, and
  schema analysis prompt for the host agent to write `.polymock/schema.md`. It
  always analyzes the whole project schema, so it accepts no objective or context
  values. The bundled
  `.schemaignore` excludes `.polymock/` artifacts from the inventory and continues
  to exclude legacy `.sandboxer/` folders. New runs use `.polymock/`; existing
  `.sandboxer/` artifacts are not migrated automatically.
  The document has four H2 sections: Database metadata, Structure, Population, and
  Procedure references. Database metadata contains Data model, Engine, and a
  Databases array of all source-declared names, deduplicated in discovery order
  (empty when none are known), without selecting a target. Data model values come
  from the Python DataModel enum rendered into the prompt: relational, document,
  key_value, graph, wide_column, vector, and time_series. Classification uses
  inspected structures and usage, allowing multiple models when demonstrated
  and stating uncertainty rather than guessing. Re-analysis replaces the old
  Scope and engine section and removes its scope narrative.
  Population details only create/insert procedures or
  equivalent application methods. Other operations are listed in a compact
  reference table with target, qualified name, operation, and source path; omit
  their parameter tables and detailed behavior. Re-analysis replaces old
  read/update/delete details with references, including shared behavior specific
  to those operations. Inspect creation bodies fully and other operations only
  enough to verify their classification and references, never by filename alone.
  The same prompt has the agent write `.polymock/schema.json`, replacing any
  existing file. Its contract is the Pydantic `ProjectSchema` model in
  `src/core/schema_file.py`, whose JSON Schema is rendered into the prompt:
  `version` (1) and `databases`, a list of databases. Each database records a
  required, unique `database` name, `data_model`, `engine`, and `targets` keyed
  by exact source-qualified names; the same target name may appear in several
  databases. Each target records root-relative `create_procedures`,
  `primary_key`, and `foreign_keys` (child `columns`, parent `references`,
  required `references_database` (the parent's database name, the target's own
  database when not cross-database; other databases are allowed),
  `referenced_columns`, optional create procedure `parameters`,
  `nullable`, and `declared`). Unknown fields, duplicate database names,
  mismatched key lengths, unsafe paths, and references to unknown databases or
  targets fail validation. Targets or databases whose required values cannot be
  established are omitted and reported in `schema.md`. `generate` loads
  `schema.json` with `load_project_schema()` before any question and takes its
  targets, create procedure paths, `data_model`, and `engine` from it; it does
  not use the data model or engine yet. `generate` takes no procedure-mapping,
  data model, or engine arguments; the host agent supplies only the root from
  `analyze` and, when stated, `target` and `record_count`.
  `generation_candidates()` in `src/core/schema_file.py` lists the targets with
  at least one create procedure, in file order, labeling each with its plain
  name or, when the name has create procedures in more than one database, with
  `<database>.<target>`. `generate` validates the root without folder
  elicitation and offers those labels as options (none fails). A target
  supplied as the optional `target` argument (trimmed, blank means not supplied;
  an exact match, or one case-insensitive match) skips target elicitation; a name matching no option
  raises a tool error listing the options, without asking. Otherwise the tool
  elicits one of the options. A count supplied as the optional
  `record_count` argument (an integer of at least 1, validated with the tool
  arguments) is honored and skips count elicitation; an invalid value fails
  argument validation without asking. Otherwise, after target selection, the
  tool asks for a record count with ordered choices 10, 50, 100, and Custom.
  Custom asks for a positive whole number with no application-imposed upper
  limit. Decline/cancel aborts completion without a default count.
  Resolvers only load and select: `resolve_project_schema`,
  `resolve_generation_target` (injected as `resolved_target`), and the count
  resolvers. After all of them, the `generate` body looks up the selected
  candidate, checks and creates `.polymock/generate/` (inside the root, not a
  file), creates the run folder (below) before staging, and gets the
  candidate and every foreign-key parent (followed transitively, depth first,
  each target once) as `(database, name)` pairs, parents first and the
  candidate last, from `ordered_targets()` (in `src/core/procedures.py`). A
  parent in another database fails; cross-database parents are not supported
  yet. `ordered_procedure_paths()` turns those targets into their
  `schema.json` create procedure paths, in the same order. `generate`
  passes that list and the folder to `stage_procedure_files()`, which only
  validates and copies those files unchanged into it, in order, preserving
  filenames.
  Sources and destinations are
  validated before copying; identical existing copies are reused, while missing
  sources, paths outside the root, and filename/content conflicts fail without
  overwriting existing files. Previously staged files are not deleted.
  Duplicate source paths are copied once. Staging errors therefore surface after
  the count is resolved.
  There are no objective or values arguments. The tool returns `project_root`,
  `target`, `procedure_paths` (the root-relative source paths from
  `ordered_procedure_paths()`, parents first), integer `record_count`, and
  `run_dir` (the run folder, passed to `populate`). After count acceptance,
  Python uses Faker to stream exactly that many data rows per copied SQL Server
  Create procedure into CSV files in a new run folder,
  `.polymock/generate/<UTC timestamp>/` (e.g. `20261130T140512Z`, with `_2`,
  `_3`, ... only if that name exists). Procedures stay shared in
  `.polymock/generate/`; run folders are never deleted. Headers are input parameter names without `@`, preserving
  declaration order; output parameters are excluded. Supported types include
  character strings with length bounds, integers, bit, decimal/numeric, money,
  float/real, date/time types, and uniqueidentifier. Unsupported signatures or
  types fail explicitly. A parameter named in the target's `schema.json`
  foreign keys (`parameters`, or `columns` when null; case-insensitive) skips
  Faker: `foreign_key_columns()` in `src/core/resolver.py` maps it to the parent
  CSV and column, and `foreign_key_resolver()` there picks random values
  of the referenced column from the parent's first create procedure CSV in the
  same run folder, read after the parent is written (each column independently;
  a missing CSV, column, or rows fails). Self-references and parents without
  create procedures use Faker. Other integer ID fields use sequential values
  starting at 1; password fields contain synthetic SHA-256 placeholder hashes,
  not plaintext. Application-specific hash formats are not inferred.
  Each CSV is named `<procedure stem>.csv` inside its run folder. Incomplete
  CSVs are removed on failure. `generate` buffers log lines in a `RunLog`
  (`src/core/logger.py`, `info()`/`error()`, each line
  `<UTC timestamp> <LEVEL> <message>`): the target and count, the ordered
  targets, the staged procedure filenames, and, from `generate_data()`, one line
  per procedure (`Generating <count> rows for <database>.<target> from <file>`).
  Once the run folder exists, the buffer is written to `logs.txt` in it when the
  run ends, on success or failure. A failure while generating CSVs leaves the
  folder with `logs.txt` and no CSVs; a failure while writing the population
  SQL keeps the CSVs and any partly written script. Failures before the run
  folder exists write no log.
  The target and count come from the `target` and `record_count` arguments or
  elicitation. The tool does not
  parse schema.md, scan for related files, return a prompt, or execute SQL.
  No arbitrary option-count limit is imposed.
  Changes to tool arguments, return fields, CSV format, or content-scanning
  behavior must be intentional and documented.
- Keep MCP stdout reserved for protocol traffic; send diagnostic logging to stderr.
  MCP host authentication is separate from direct provider API authentication.
- After the CSVs, `generate` calls `create_population_sql()` in
  `src/core/population.py`, pairing each CSV with its staged procedure (same
  stem) in parents-first order. It writes
  `<run folder>/NN_<procedure stem>_Populate.sql`, numbered from `01` (wider
  when there are more than 99) so name order is execution order. Each file
  includes the staged definition and a new parameterless population procedure,
  `<procedure>_Populate`, with one `EXEC` per CSV record. Unicode literals are
  escaped; SQL Server converts values to the source procedure's parameter
  types; output parameters receive NULL without capturing their values.
  Existing files are never replaced. There is no `.polymock/populate/` folder.
- `populate` is the MCP tool that executes a run's population SQL against the
  target Docker container. It accepts `project_root` (validated like
  `generate`'s), `run_dir` from `generate`, and a required `target` database
  name from verified schema information or user input. It lists Docker
  contexts with `docker context ls`, and elicits a context. It then uses explicit
  `docker --context <name> ps --no-trunc` to list running containers and elicits
  a container name. Choices show names, with images in the prompt for context.
  After selection, it checks that `run_dir` is a run folder directly inside
  `.polymock/generate/`, and calls `execute_population_sql()` for each
  `*_Populate.sql` in it, sorted by name (parents first), applying its procedure
  definitions and executing its population procedure in the selected context,
  container, and database. It returns `run_dir`, `docker_context`,
  `container_name`, `database`, `sql_files`, and `status="executed"` only after
  all executions succeed. Failures raise a tool error; generated files remain.
  Scripts are not wrapped in one transaction, so earlier scripts stay applied.
  Discovery failures, empty lists, and declined selections abort without a
  default target. Never switch Docker's active context for this workflow.
- `execute_population_sql()` in `src/core/population.py` is the execution helper
  called by the MCP `populate` tool. Supply the SQL file, Docker context,
  container name, and database; the procedure name is optional and defaults to
  the last procedure declared in the generated file, excluding comments and
  string literals. It streams the script and a final `EXEC` through
  `docker exec -i` and sqlcmd in a Linux SQL Server container. Authentication uses
  the container's SQLCMDPASSWORD or MSSQL_SA_PASSWORD without passing a password
  in arguments.
  It captures output and raises on Docker/SQL errors or timeout.

## Implementation conventions

- We are building the MVP. Keep changes focused on the requested functionality
  and avoid speculative features or unnecessary abstractions.
- Do not add automated tests at this stage unless explicitly requested. Use
  focused smoke checks for validation.
- Follow the existing typed Python style: four-space indentation, snake_case
  functions, descriptive docstrings, and `pathlib.Path` for filesystem paths.
- Reuse the existing frozen, slotted dataclasses for immutable domain models and
  Pydantic models for MCP input validation. Keep core logic provider-independent.
- Prefer the standard library and existing dependencies for small changes.
- Keep credentials in environment variables or an untracked `.env`; never include
  secret values in code, documentation, logs, or generated artifacts.
- Leave generated binaries, build output, caches, and local IDE files untracked.
- Update `README.md` only with explicit developer permission. A code change alone
  does not authorize a README update; do not update it routinely with each edit.
- The README is the repository's quick-start guide. Keep approved edits very
  succinct and focused on what users need to install, configure, and run PolyMock.
  Leave implementation details and exhaustive feature lists out of the README.

## Validation and delivery

- The **Sanity tests** workflow runs `analyze`, `generate`, and `populate` through the Claude
  CLI on same-repo PRs. Its jobs share `.github/actions/setup-polymock`.
  There is no other committed test suite, and no configured lint/type checker. Do not
  claim a test or lint command exists without checking configuration.
- Run checks proportionate to the change and report what passed or could not run.
  Use `git diff --check` for whitespace validation and review the final diff.
- For inventory changes, smoke-check eligible and ineligible extensions, uppercase
  extensions, extensionless files, final-suffix matching (`schema.sql.bak`), nested
  relative paths, stable ordering, exact counts, and absence of content reads.
  The blog example has 21 SQL files: four table definitions, 16 stored procedures,
  and `init.sql`; all are eligible under the broad candidate policy.
- Use temporary fixtures and remove verification output after checking it. For
  entry-point or packaging changes, initialize an MCP session and list tools, and
  build when relevant. Documentation-only changes do not require rebuilding the
  executable.
- PR CI sets the version from the PR's `release:*` label (default patch) and commits
  it to `pyproject.toml`, `uv.lock`, and both `plugin.json` files, all under `src/`,
  so do not bump versions by hand. It then checks that those versions match and are higher than `main`'s,
  checks dependencies, and builds native executables for Linux x86_64,
  Windows x86_64, and macOS arm64/x86_64. Release automation runs on `main`; follow
  `CONTRIBUTING.md` for release labels and versioning.
  After all builds succeed, it publishes native archives as OCI artifacts to GHCR
  with ORAS using `<release tag>-<target>` tags, then publishes GitHub Release
  assets. The GHCR package path is the lowercase repository path. Package owners
  must enable public visibility for anonymous ORAS downloads.
