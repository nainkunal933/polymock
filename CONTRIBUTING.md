# Contributing to PolyMock

## Run your local code

With uv 0.12.23 or newer, run one of these from the root of the checkout:

```sh
# Claude Code
claude mcp add polymock-dev -- uv run --locked --project "$PWD/src" "$PWD/src/main.py"

# Codex
codex mcp add polymock-dev -- uv run --locked --project "$PWD/src" "$PWD/src/main.py"
```

Start a new session and check the connection with `/mcp`. To load later code changes,
reconnect `polymock-dev` from `/mcp` in Claude Code, or start a new Codex session.

## Update the installed plugin

Run the commands for your tool, then start a new session:

```sh
# Claude Code
claude plugin marketplace update polymock-marketplace
claude plugin update polymock@polymock-marketplace

# Codex
codex plugin marketplace upgrade polymock-marketplace
```

## Build an executable

```sh
uv sync --directory src --locked --group build
uv run --project src --locked --group build scripts/build.py
```

This creates `dist/polymock` (Linux/macOS) or `dist/polymock.exe` (Windows) for
the current platform. Use `--output-dir PATH` to change the destination. To check
that it starts, run it with no arguments: it writes a startup message to stderr,
then waits for MCP requests. Press Ctrl+C to stop.

## Automated native builds

The **Test builds** workflow checks all four native builds on PR updates. The
**Build executables** workflow runs on pushes to `main` and publishes releases
after all builds succeed. Both workflows upload an archive containing the
executable, the README, and the license:

| Artifact | Target |
| --- | --- |
| `polymock-linux-x86_64` | Linux x86_64, glibc 2.35 or newer (Ubuntu 22.04 baseline) |
| `polymock-windows-x86_64` | Windows x86_64 |
| `polymock-macos-arm64` | macOS 15 or newer, Apple Silicon |
| `polymock-macos-x86_64` | macOS 15 or newer, Intel |

Download an artifact from a successful workflow run and extract both the
GitHub artifact wrapper and the archive inside it. Windows uses ZIP; Linux
and macOS use tar.gz to retain executable permissions. These are portable
executables, not OS installer packages. Workflow artifacts expire after 30 days.

## Releases

Before merging a PR, apply a release label:

| Label | Version bump |
| --- | --- |
| `release:patch` | Bug fixes |
| `release:minor` | New features |
| `release:major` | Breaking changes |

Unlabeled PRs default to patch, and the largest label wins. The **Bump version**
workflow applies the label to the version on `main` and commits the result to the
PR in `pyproject.toml`, `uv.lock`, and both `plugin.json` files, all under `src/`. Changing the label
recalculates it. Run `git pull` before pushing more work to the PR.

The same workflow then fails the PR unless those files agree and the version is
higher than the one on `main`. Update the PR branch after another PR merges to
get the next version. If the version lines conflict, keep either side; CI corrects
them. CI cannot push to fork PRs, so a maintainer must bump those by hand.

The bump is pushed with a write-enabled deploy key, stored as the
`VERSION_BUMP_DEPLOY_KEY` Actions secret, so that the PR checks run on it.

After a merge, CI builds the version in `src/pyproject.toml`. When all builds succeed,
it creates the Git tag and release. A version that is already released is skipped. Download binaries from **GitHub Releases**.

The same archives are also published to **GitHub Packages** in GHCR, before the
GitHub Release is created. Install ORAS, then download a platform archive with:

```sh
oras pull ghcr.io/OWNER/REPOSITORY:v0.1.1-windows-x86_64
```

Replace `OWNER/REPOSITORY` with the lowercase repository path and use the desired
release version and target from the table above. Extract the downloaded archive
before running the executable. These are OCI artifacts, not Docker images.

After the first publication, set the GHCR package visibility to **Public**
in GitHub package settings to allow anonymous downloads.
