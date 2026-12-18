# Agent notes — Medeia-Macina CLI frontend

This repo is the CLI frontend for Medeia-Macina. The core engine and API live in the separate `Medeia-Macina-API` repo and must be installed in the same environment.

## Layout

| Path | Role |
|---|---|
| `CLI.py` | Typer app, REPL, pipeline parsing, `@N` selection, `.config` UI |
| `scripts/cli_entry.py` | `mm` / `medeia` entrypoint; routes commands through `medeia_api.client` |
| `pyproject.toml` | CLI package metadata and console entry points |
| `scripts/run_tests_serial.ps1` | Local test runner helper |

## Rules

- Keep this repo frontend-only. Core cmdlets, pipeline executor, plugins, config/DB, and HTTP API belong in `Medeia-Macina-API`.
- Import shared/core code from the installed `medeia-macina-api` package (`SYS`, `PluginCore`, `cmdlet`, `cmdnat`, `API`, `medeia_api`).
- The CLI talks to the API via `medeia_api.client`; API package also exposes `medeia_api.server`.
- Installer lives in `Medeia-Macina-API/scripts/bootstrap.py` (`--frontend cli` or `both`).
- Do not commit unless explicitly asked.
