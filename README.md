# Brookmere Review Migration

Migrate engineer reviews between different versions of pipeline-generated claims.

**Current status:** project scaffolding only. No matching logic, application code, or assessment data is included.

Incorrect transfers are worse than lost reviews. Uncertain matches belong in a human review queue, and reviews must never move across regions. See [AGENTS.md](AGENTS.md) for the persistent project rules.

## Folder layout

| Path | Purpose |
| --- | --- |
| `data/raw/` | Original assessment files. Place them here. Do not edit them. |
| `data/processed/` | Derived data produced by the migration. |
| `src/brookmere/` | Application code. |
| `tests/` | Automated tests. |
| `evaluation/` | Evaluation scripts, metrics, and results. |
| `docs/` | Technical documentation and decision records. |
| `traces/` | Coding-agent and chat-model session records. See `traces/OFFLINE.md`. |
| `scripts/` | Utility scripts. |
| `.cursor/rules/` | Persistent Cursor instructions. |

## Python environment

Requires Python 3.11 or newer. Development tools are pytest and Ruff. There are no application dependencies, LLM frameworks, or paid external services.

`uv sync --group dev` has already created `.venv` with CPython 3.11.17, pytest 9.2.0, and Ruff 0.17.8. The lockfile is `uv.lock`. The system `python3` on this machine is 3.14.8, which also satisfies the requirement.

With [uv](https://docs.astral.sh/uv/) installed:

```bash
uv sync --group dev
source .venv/bin/activate
```

Without uv:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install "pytest>=8.3.0" "ruff>=0.8.0"
```

## Tests and lint

```bash
pytest
ruff check .
ruff format --check .
```

`pytest` exits with code 5 until test modules are added. That is expected at this stage.

## Assessment data

Put the original assessment files in `data/raw/`. Those files are gitignored. Do not modify them, and do not commit them.
