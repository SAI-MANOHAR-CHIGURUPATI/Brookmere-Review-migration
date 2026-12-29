# AGENTS.md

## Objective

Migrate engineer reviews between different versions of pipeline-generated claims.

Incorrect review transfers are worse than lost reviews.

## Transfer rules

- Send uncertain matches to a human review queue.
- Never transfer a review across regions.
- Include an explanation and supporting evidence with every automatic transfer.
- Make migration deterministic, idempotent, auditable, and restartable.
- Preserve review provenance across versions, including V1 to V2 to V3.
- Never modify original assessment files. Read them only from `data/raw/`.
- Never invent dataset findings or evaluation results. Report only measurements produced from files that are actually present.
- Do not generate claims, reviews, or assessment data.

## Engineering

- Prefer simple, explainable, and testable solutions.
- Do not introduce an LLM unless there is a clear justification. Write that justification in `docs/` and wait for approval before adding the dependency.
- Do not add paid external services. The project must run on an ordinary laptop.
- Use Python 3.11 or newer, pytest, and Ruff.
- Work incrementally. Wait for approval before implementing major functionality.
- Do not implement matching, data loading, or other application behavior until it is explicitly requested.
- Do not add empty Python modules.

## Git

- The default branch is `main`. Do not configure a remote unless asked.
- Do not commit assessment data in `data/raw/` or derived data in `data/processed/`.
- Create a commit only when the user asks.
- Every commit must identify the coding-agent session responsible for the changes:

```text
<imperative summary of why the change exists>

Session: <session id>
```

Take `<session id>` from the identifier in the native session export. When no native export supplies an id, write `Session: unavailable` and add a declaration to `traces/OFFLINE.md` in the same change. Never invent a session id.

## Traces

- Store native, unedited session exports and tool-call records in `traces/`.
- Append a `traces/MANIFEST.csv` row only for a file that is already stored. Compute `sha256` from the stored bytes.
- Manifest columns are `path`, `tool_version`, `session_id`, `start_time`, `end_time`, and `sha256`.
- Do not add placeholder or reconstructed sessions.
- No project command has been verified to export a complete native session. Follow `traces/OFFLINE.md`.

## Layout

- `data/raw/` — immutable assessment inputs.
- `data/processed/` — derived outputs.
- `src/brookmere/` — application code.
- `tests/` — automated tests.
- `evaluation/` — evaluation scripts, metrics, and results.
- `docs/` — technical documentation and decision records.
- `traces/` — session records and the offline-work log.
- `scripts/` — utility scripts.
- `.cursor/rules/` — persistent Cursor instructions.
