# Medeia-Macina CLI Frontend

This repo contains the terminal frontend (`mm` / `medeia`) for Medeia-Macina. The core engine, plugins, pipeline, config/database, and HTTP API live in the separate `Medeia-Macina-API` repository.

## Install

Run the main installer from `Medeia-Macina-API`:

```bash
python ../Medeia-Macina-API/scripts/bootstrap.py --frontend cli
# or install CLI + API + Web GUI:
python ../Medeia-Macina-API/scripts/bootstrap.py --frontend both
```

The installer creates the venv in `Medeia-Macina-API`, installs the API/core package, then installs this CLI frontend editable into the same venv.

## Usage

```bash
mm                         # interactive REPL
mm file -search "test"     # one-shot commands route through the API
mm api --start             # manage the background API service
```

Inside the REPL use `.help`, `.config`, `@N` row selections, and `|` pipelines.

See `Medeia-Macina-API/docs/` for core, plugin, and troubleshooting documentation.
