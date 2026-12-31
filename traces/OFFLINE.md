# Offline work

Offline work is any change made without a stored native session export. That includes hand edits, and coding-agent or chat-model work whose unedited session export and tool-call record are not available.

`traces/MANIFEST.csv` is only for files that are stored in this repository. Do not add a manifest row to stand in for a missing export, and do not reconstruct a session from memory.

## How to declare offline work

Append one declaration under [Declarations](#declarations) in the same change as the work. Use this form:

```text
### YYYY-MM-DD HH:MM — short title

- Declared at: YYYY-MM-DD HH:MM
- Worked at: YYYY-MM-DD HH:MM to HH:MM
- Author: person or coding agent that did the work
- Commit: hash after the commit exists, or "none" if there is no commit yet
- Session id: unavailable
- Files: paths created or edited
- What was done: one short paragraph
```

Times are local time, UTC+5:30, written as `HH:MM`. Leave `Session id` as `unavailable` unless a native export provides the id. Do not invent one. If the exact work time is unknown, say so and give only the bound that the files support.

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

Rechecked on 2026-12-31 at 17:06 while writing these declarations, and again at 17:26 when times were added. A complete native export stored in this repository is still **not** verified.

- `cursor` is now version 3.37.9. No session-export command was verified in this change.
- Local agent-transcript `.jsonl` files are now present under the project directory named above. Those files were not copied into `traces/`. They are not listed in `traces/MANIFEST.csv`.
- The current agent-store `files` directory is still empty.
- This repository currently has no commits and no remote. Session ids below stay `unavailable`.

The declarations below record work done in this project, including files later deleted, replaced, or moved to the sibling folder `brookmere-review-migration-deterministic`. They were written from the current repository, file timestamps, and the local transcript files. Those local files are a work record for these declarations. They are not the stored native export required by the task brief.

The work falls into these phases:

- Process scaffolding: project folders, Git, and the first commit
- Data inspection: pack placement and `docs/dataset_inspection.md`
- Design notes before architecture: the first design, database, and architecture documents
- Architecting the workflow: rules-only architecture, then rules-and-model architecture
- Scripts: database importer, rules-only MVP, then the current `src/` tool
- Evaluating: labelled-example checks, rules-only results, then model results
- Other improvements: undo, live-demo readiness, layout cleanup, and version 3 checks
- README and submission setup: clone-and-run instructions, live-demo folders, and these declarations

`docs/dataset_inspection.md` is no longer in this repository. A copy remains in the sibling deterministic folder.

## Declarations

### 2026-12-29 14:18 — project scaffolding

- Declared at: 2026-12-29 14:43
- Worked at: 2026-12-29 14:18 to 14:43
- Author: coding agent (Grok 4.7 in Grok Build)
- Files: `README.md`, `AGENTS.md`, `pyproject.toml`, `uv.lock`, `.gitignore`, `.cursor/rules/brookmere-migration.mdc`, `traces/MANIFEST.csv`, `traces/OFFLINE.md`, and `.gitkeep` files that hold the empty project directories
- What was done: Created the project folders, Python tool configuration, persistent agent instructions, and an empty trace manifest. Initialized Git on `main` with no commit and no remote. No application code or assessment data was added.

### 2026-12-29 14:27 — assessment pack placed in the repository

- Declared at: 2026-12-31 17:06
- Worked at: 2026-12-29 14:27, from the file timestamps; the exact start time is unknown
- Author: person working in this repository; the placing session is not in the stored transcripts
- Files: `data/raw/README.md`, `data/raw/asset_renames.csv`, `data/raw/assets.csv`, `data/raw/claims_v1.jsonl`, `data/raw/claims_v2.jsonl`, `data/raw/labelled_examples.jsonl`, `data/raw/pipeline_changelog_v2.md`, `data/raw/product_owner_note.md`, `data/raw/reviews_v1.jsonl`, `data/raw/sources.jsonl`
- What was done: The assessment pack appeared under `data/raw/` after scaffolding and before dataset inspection. The current copies under `data/v2/raw/` match the original candidate pack byte for byte. No agent transcript in this workspace records the copy.

### 2026-12-29 14:59 — dataset inspection

- Declared at: 2026-12-29 15:09
- Worked at: 2026-12-29 14:59 to 15:09
- Author: coding agent (Grok 4.7 in Grok Build)
- Files: `docs/dataset_inspection.md`, `traces/OFFLINE.md`
- What was done: Read every file in `data/raw/` and wrote the measured inspection findings to `docs/dataset_inspection.md`. Original assessment files were not modified. No migration code was added. That inspection note was later removed from this repository and kept in the sibling deterministic folder.

### 2026-12-29 14:43 — initial commit and private remote

- Declared at: 2026-12-29 14:59
- Worked at: 2026-12-29 14:43 to 14:59
- Author: coding agent (Grok 4.7 in Grok Build)
- Commit: none in the current repository; the earlier repository had commit `9aae92d`
- Files: Git history and remote setup for the scaffolded repository
- What was done: Created the initial commit `chore: initialize project` at 14:44 and pushed that commit to a private GitHub repository. The assessment files in `data/raw/` were left untracked. That earlier Git history is not present in this repository now.

### 2026-12-29 17:42 — task brief added

- Declared at: 2026-12-29 17:46
- Worked at: 2026-12-29 17:41 to 17:46
- Author: person working in this repository; the placing session is not in the stored transcripts
- Files: `Task Brief.md`
- What was done: The candidate task brief was added to the repository. Later sessions read it. No agent transcript in this workspace records that file being written.

### 2026-12-29 17:54 — design notes and architecture

- Declared at: 2026-12-29 18:06
- Worked at: 2026-12-29 17:54 to 18:06
- Author: coding agent (Grok 4.7 in Grok Build)
- Files: `docs/decision_note.md`, `docs/architecture.md`
- What was done: Before the first implementation session, design notes, and an architecture document was written. The later implementation session treated those files as the approved references. The authoring session is not among the local transcripts for this workspace.

### 2026-12-30 03:47 — brief review, labelled cases, and rules-only MVP

- Declared at: 2026-12-30 12:06
- Worked at: 2026-12-30 03:47 to 12:03
- Author: coding agent in Grok Build, with hand-prepared case notes from the candidate
- Files: `migrate.py`, `evaluate.py`, `tests/test_migrate.py`, `README.md`, `data/processed/reviews_temp_v2.jsonl`
- What was done: Re-read the task brief and the pack, walked through document ids, splits and merges, and confidence values, and reviewed five hand-mapped labelled cases the candidate had collected. The candidate then chose a rules-only MVP. The session built `migrate.py`, `evaluate.py`, tests, and README notes, and scored the labelled examples. Those scripts and notes were later replaced.

### 2026-12-30 12:55 — live-demo readiness and model discussion

- Declared at: 2026-12-30 13:07
- Worked at: 2026-12-30 12:55 to 13:07
- Author: coding agent in Grok Build
- What was done: Compared the tool with the task brief for the live demo, including hidden version 2 files and a later version 3 hop. Discussed whether a model should be added for unseen wording and future changelog language. No files were changed.

### 2026-12-30 13:11 — undo, evaluation write-up, and first decision notes

- Declared at: 2026-12-30 13:19
- Worked at: 2026-12-30 13:11 to 13:19
- Author: coding agent in Grok Build
- Files: `src/undo.py`, `src/matching.py`, `src/migrate.py`, `src/storage.py`, `evaluation/benchmark.py`, `evaluation/RESULTS.md`, `docs/decision_note.md`, `docs/product_owner_reply.md`, `tests/test_migrate.py`, `README.md`
- What was done: Added undo, measured runtime and cost for the rules-only tool, and wrote the first evaluation results, decision note, and product-owner reply for that tool. Those documents were later replaced when the current tool was built. The rules-only versions now live in the sibling deterministic folder.

### 2026-12-30 13:26 — version 3 and hidden-pack questions

- Declared at: 2026-12-30 13:28
- Worked at: 2026-12-30 13:26 to 13:28
- Author: coding agent in Grok Build
- What was done: Checked whether the rules-only tool could run on a new pack and carry reviews onward to version 3, including asset and wording changes of the kind seen from version 1 to version 2. No files were changed.

### 2026-12-30 15:15 — rules-only code walkthrough

- Declared at: 2026-12-30 16:06
- Worked at: 2026-12-30 15:15 to 16:06
- Author: coding agent in Grok Build
- What was done: Explained the rules-only scripts, the data folder, and the command-line arguments, including a claim walkthrough. No files were changed.

### 2026-12-31 00:17 — version 3 rename questions on the rules-only tool

- Declared at: 2026-12-31 00:37
- Worked at: 2026-12-31 00:17 to 00:37
- Author: coding agent in Grok Build
- What was done: Checked whether the rules-only tool could handle unknown version 3 renames without a person supplying aliases, and whether a model would be needed for that. No files were changed.

### 2026-12-31 00:58 — labelled-example check on the rules-only tool

- Declared at: 2026-12-31 00:58
- Worked at: 2026-12-31 00:58 to 00:58
- Author: coding agent in Grok Build
- What was done: Re-ran the rules-only evaluation against the 40 labelled examples and confirmed the saved output matched a fresh run. No files were changed.

### 2026-12-31 01:00 — rules-and-model tool built beside the earlier tool

- Declared at: 2026-12-31 01:16
- Worked at: 2026-12-31 01:00 to 01:16
- Author: coding agent in Grok Build, after the candidate added API keys
- Files: `hybrid-pipeline/`, including `carryover/` modules, `tests/test_pipeline.py`, `docs/decision_note.md`, `docs/product_owner_reply.md`, `evaluation/RESULTS.md`, `README.md`, `env.example`, `.env`
- What was done: Left the earlier tool untouched and built a new rules-and-model carry-over tool in `hybrid-pipeline/`. The candidate added keys in `.env` by 01:08. The session then ran the tool with `gpt-oss-120b`, saved rules-only and model results, and wrote the decision note and product-owner reply for that tool. `.env` stays untracked.

### 2026-12-31 09:15 — architecture of the rules-and-model workflow

- Declared at: 2026-12-31 09:15
- Worked at: 2026-12-31 09:15 to 09:15
- Author: coding agent in Grok Build
- Files: `hybrid-pipeline/docs/architecture.md`, `hybrid-pipeline/README.md`
- What was done: Drew the architecture diagrams for the new rules-and-model tool after its decision notes and scripts already existed. That architecture file was later moved to `docs/architecture.md` in this repository.

### 2026-12-31 09:19 — SQLite cache explanation

- Declared at: 2026-12-31 09:19
- Worked at: 2026-12-31 09:19 to 09:19
- Author: coding agent in Grok Build
- What was done: Explained why the rules-and-model tool stores cached model answers and run state in SQLite. No files were changed.

### 2026-12-31 09:21 — split into this repository and layout cleanup

- Declared at: 2026-12-31 09:44
- Worked at: 2026-12-31 09:21 to 09:44
- Author: coding agent in Grok Build
- Files: this repository after the split, including `src/`, `evaluation/evaluate.py`, `tests/test_pipeline.py`, `docs/architecture.md`, `docs/decision_note.md`, `evaluation/RESULTS.md`, `README.md`, `.gitignore`, `traces/OFFLINE.md`, and the sibling folder `brookmere-review-migration-deterministic`
- What was done: Copied the rules-only tool into the sibling folder and made this repository the rules-and-model tool. Then moved runtime modules into `src/`, kept scoring in `evaluation/`, dropped `run.sh` and `PYTHONPATH`, wrote output under the data folders, and removed wording that described this repository as a companion project. A new Git directory was created here. This repository now has no commits.

### 2026-12-31 09:46 — version 3 rename questions on the current tool

- Declared at: 2026-12-31 09:49
- Worked at: 2026-12-31 09:46 to 09:49
- Author: coding agent in Grok Build
- What was done: Checked whether the current changelog parser and model fallback could handle rename wording that differs from the version 2 changelog, and where the tool would still fail. No files were changed.

### 2026-12-31 10:04 — architecture walkthrough and clone-and-run evaluation

- Declared at: 2026-12-31 16:38
- Worked at: 2026-12-31 10:04 to 16:38
- Author: coding agent in Grok Build
- Files: `docs/architecture.md`, `README.md`, `.gitignore`, `src/llm.py`, `evaluation/RESULTS.md`, `evaluation/results/run1_output.jsonl`, `evaluation/results/run1_examples.jsonl`, `evaluation/results/run1_report.json`, `evaluation/results/summary.json`
- What was done: Walked through the architecture with real claims, added the bad-input stop to the diagram, removed an unused version 3 path, and corrected README statements that did not match the CLI. Then prepared the repository so a clone could run, stopped ignoring the assessment pack, and saved one measured model evaluation run. A five-repeat model evaluation stopped after the first run because the provider daily request limit was reached. Repeat-run agreement was not invented.

### 2026-12-31 15:21 — live-demo folders, README, and saved assessment results

- Declared at: 2026-12-31 16:15
- Worked at: 2026-12-31 15:21 to 16:15
- Author: coding agent in Grok Build
- Files: `README.md`, `docs/architecture.md`, `src/cli.py`, `evaluation/evaluate.py`, `tests/test_pipeline.py`, `.gitignore`, `.cursor/rules/brookmere-migration.mdc`, `data/v2/`, `data/live/`
- What was done: Documented that other OpenAI-compatible models can be selected from `.env`. Moved the assessment pack to `data/v2/` and added empty `data/live/` folders for the hidden version 2 pack and version 3 files. Kept live-demo runs from overwriting the saved assessment output. Removed the unused `data/v3` folders after version 3 was placed under `data/live/`.

### 2026-12-31 17:06 — offline work declarations for the whole project

- Declared at: 2026-12-31 17:26
- Worked at: 2026-12-31 17:06 to 17:26
- Author: coding agent (Composer in Grok Build)
- Files: `traces/OFFLINE.md`
- What was done: Rechecked the local trace situation and wrote declarations for the work done in this project, grouped from scaffolding and inspection through design notes, architecture, scripts, evaluation, later improvements, and submission setup. At 17:26, `HH:MM` times were added to every declaration. No session export was copied into `traces/`, and no manifest row was added.

### 2026-12-31 18:14 — commit and push current local files

- Declared at: 2026-12-31 18:15
- Worked at: 2026-12-31 18:14 to 18:15
- Author: coding agent (Composer in Grok Build)
- Commit: none yet
- Session id: unavailable
- Files: `traces/OFFLINE.md`, and the current repository contents committed as `brookmere-review-migration-full`
- What was done: Prepared the current local files for a first commit on this repository and a push to the existing GitHub remote `SAI-MANOHAR-CHIGURUPATI/Brookmere-Review-migration`. `.env` and other ignored runtime files stay untracked. No session export was copied into `traces/`, and no manifest row was added.

### 2026-12-31 19:31 — README project description

- Declared at: 2026-12-31 19:33
- Worked at: 2026-12-31 19:31 to 19:33
- Author: coding agent (Composer in Grok Build)
- Commit: none yet
- Session id: unavailable
- Files: `README.md`, `traces/OFFLINE.md`
- What was done: Extended the README opening so it states the Brookmere problem, why reviews vanish after a pipeline upgrade, what the tool carries, what the assessment pack contains, and the needs the tool is built around. The later run instructions were left as they were. No session export was copied into `traces/`, and no manifest row was added.
