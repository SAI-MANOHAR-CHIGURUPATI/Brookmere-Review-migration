# Offline work

Offline work is any change made without a stored native session export. That includes hand edits, and coding-agent or chat-model work whose unedited session export and tool-call record are not available.

`traces/MANIFEST.csv` is only for files that are stored in this repository. Do not add a manifest row to stand in for a missing export, and do not reconstruct a session from memory.

## How to declare offline work

Append one declaration under [Declarations](#declarations) in the same change as the work. Use this form:

```text
### YYYY-MM-DD — short title

- Declared at: YYYY-MM-DD
- Author: person or coding agent that did the work
- Commit: hash after the commit exists, or "none" if there is no commit yet
- Session id: unavailable
- Files: paths created or edited
- What was done: one short paragraph
- Why no native trace is attached: the specific reason
```

Leave `Session id` as `unavailable` unless a native export provides the id. Do not invent one.

When a native export later becomes available:

1. Copy the export into `traces/` without editing it.
2. Compute `sha256` from the stored file.
3. Append one row to `traces/MANIFEST.csv` with `path`, `tool_version`, `session_id`, `start_time`, `end_time`, and `sha256`.
4. Keep the offline declaration. Add the manifest path and checksum to it so the later file can be matched to the work.

## Trace export on this machine

Checked on 2026-12-29 while scaffolding this repository. A complete native export is **not** verified.

- `cursor` is the Grok Build launcher, version 3.36.16. `cursor --help` has no session-export command.
- `grok` is not on `PATH`.
- `cursor agent` is not installed. Invoking it starts an install from `https://cursor.com/install`; that install was not completed.
- The project directory `~/.cursor/projects/Users-levitate-Personal-Indium-brookmere-review-migration` contains no `agent-transcripts` directory and no `.jsonl` files.
- The current agent-store `files` directory was empty at the time of the check.

Public writeups describe an in-app transcript export and third-party readers of Cursor's local database. Neither was run here. Those writeups also say the in-app export omits tool-call records, so it must not be treated as the native tool-call log unless a later check shows otherwise.

Until an export command is verified, copy only files the tool itself wrote, leave them unedited, and declare anything else here.

## Declarations

### 2026-12-29 — project scaffolding

- Declared at: 2026-12-29
- Author: coding agent (Grok 4.7 in Grok Build)
- Commit: none
- Session id: unavailable
- Files: `README.md`, `AGENTS.md`, `pyproject.toml`, `uv.lock`, `.gitignore`, `.cursor/rules/brookmere-migration.mdc`, `traces/MANIFEST.csv`, `traces/OFFLINE.md`, and `.gitkeep` files that hold the empty project directories
- What was done: Created the project folders, Python tool configuration, persistent agent instructions, and an empty trace manifest. Initialized Git on `main` with no commit and no remote. No application code or assessment data was added.
- Why no native trace is attached: No verified command exported this session, and no native transcript file was present for this workspace. The session id was not taken from a native export.
