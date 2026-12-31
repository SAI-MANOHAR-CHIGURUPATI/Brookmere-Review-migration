# Brookmere review migration

Brookmere Water is a fictional utility. An extraction pipeline reads its failure reports, work orders and field-crew chat, and pulls out structured claims such as "pump P-12 failed because the seal wore out". Engineers then confirm or reject each claim. Those confirmations and rejections are the reviews this tool keeps.

Each claim id is a hash of the claim content and the pipeline version. When the team improves the pipeline, every claim gets a new id, so the old reviews no longer attach to anything. Re-reviewing everything takes the engineers days, so the team stopped upgrading the pipeline.

This tool carries version 1 reviews onto matching version 2 claims. The same path runs again for version 3, using the reviews that already carried. The output is one JSONL row per target claim the tool acts on: a **carry**, with the engineer's decision, or a **queue** item for a person to check. A claim with no row stays unreviewed.

The assessment pack in `data/v2/raw/` is synthetic. It has 161 source documents in two regions, Rheinland and Konkan. Failure reports and work orders are formal. Crew chat is short and informal, with typos and shorthand. Some documents were edited between the two pipeline runs. The pack also has an asset register, a list of asset renames, 328 version 1 claims with 271 engineer reviews, 371 version 2 claims, a changelog of what version 2 changed, and 40 hand-labelled examples of which version 1 claim corresponds to which version 2 claim.

The tool is built around these needs:

- Carry a review when the new claim still means the same thing. Attaching a confirmation to a changed claim puts an engineer's name on something they never agreed to.
- Send uncertain matches to a short human queue, with the reason for each. Keep that queue as small as the safety checks allow.
- Record why each review was carried and which evidence supports it. An engineer can undo a carry.
- Keep Rheinland and Konkan apart. A review stays in its own region.
- Give the same result on a rerun, apply nothing twice, and resume safely after an interruption.
- Let other software call the tool automatically after each pipeline release.

Fixed rules decide the clear cases. `gpt-oss-120b` judges reworded claims and predicate renames that the rules cannot read. A model-approved carry still has to pass the safety checks. The model never sees the engineer's decision. Scores from the saved runs are in `evaluation/RESULTS.md`.

## Setup

Needs Python 3.10 or newer and no extra packages. Any ordinary laptop works, because the model runs on a hosted API.

The assessment pack is already in `data/v2/raw/`. A clone can run without downloading extra files.

1. Copy the example env file and put your API key in it:

```sh
cp env.example .env
```

Set `LLM_API_KEY=...` in `.env`. The provider is detected from the key prefix. Set `LLM_PROVIDER` if detection fails.

The default model is `gpt-oss-120b`. You can use any other OpenAI-compatible model that returns JSON: set `LLM_MODEL` in `.env`, and for a custom server also set `LLM_BASE_URL`. See `env.example`.

2. Check the connection: `python3 src/cli.py check`

## Run

```sh
python3 src/cli.py run
```

This reads `data/v2/raw` and writes `data/v2/processed/reviews_v2.jsonl` and `data/v2/processed/report_v2.json`. If there is no API key, run `python3 src/cli.py run --no-llm`. That uses the rules only and queues every reworded claim. A run without a key and without `--no-llm` stops with exit code 2.

The output file has one `carry` or `queue` row for each target claim the tool acts on. A carry row has the decision, reason, evidence and provenance. A queue row has the reason and evidence. Dropped reviews are not written to this file.

The same JSON report is printed to the terminal. It includes counts, predicate mappings, token use and cost.

## How a claim is decided

```mermaid
flowchart TD
    A[Load and validate] --> B[Normalise assets and locate evidence]
    B --> C{Predicate renamed?}
    C -->|stated in changelog| D[Apply mapping]
    C -->|unclear| E[Model proposes mapping, data must support it]
    C -->|no| F
    D --> F[Group by region and document]
    E --> F
    F --> G{Identical claim?}
    G -->|yes, checks pass| H[Carry]
    G -->|yes, a check fails| Q[Queue]
    G -->|no| I{Split, merge, negation, edited text or other guard?}
    I -->|yes| Q
    I -->|no| J[Ask model 3 times]
    J -->|all say same| H
    J -->|all say unrelated| X[Drop and log]
    J -->|anything else| Q
```

**Rules** (`src/data.py`, `src/vocab.py`, `src/engine.py`)

- Claims are compared only within the same region and document.
- Asset renames follow `asset_renames.csv`, including chains. Informal ids such as `P5` resolve to `P-05` when only one asset fits.
- Explicit renames in the changelog, such as "`root_cause` is now `caused_by`", are applied if the data does not contradict them.
- An identical claim carries when polarity matches, the supporting sentence is unchanged and the match is one-to-one.
- Splits, merges, polarity flips, edited evidence, duplicates and changed assets go to the queue.

**Model** (`src/llm.py`, `src/prompts.py`)

- *Reworded claims.* The model labels each pair `same`, `split`, `merged`, `meaning_changed`, `unrelated` or `unsure`. It is sampled three times and a carry needs three `same` votes. It never sees the engineer's decision.
- *Predicate renames.* If the changelog wording is not recognised, the model proposes mappings. A proposal is used only when all samples agree and at least three claims, and 60% of the overlap on both sides, support it.

## Other commands

```sh
python3 src/cli.py explain <claim_id>
python3 src/cli.py undo <claim_id> --reason "wrong asset"
python3 evaluation/evaluate.py --repeats 5
python3 evaluation/evaluate.py --no-llm --results evaluation/rules_only
python3 -m unittest discover -s tests
```

`explain` and `undo` need a completed run first. The tests need no API key and no pack.

`evaluate.py` writes one output, example score and report per run, plus `summary.json`. The saved model run is in `evaluation/results/`. The saved rules-only run is in `evaluation/rules_only/`. Numbers from those files are in `evaluation/RESULTS.md`.

## Live demo

Leave `data/v2/` as the assessment pack. The hidden v2 pack and the version 3 files go in `data/live/`. Those folders start empty. A `--live` run does not write to `data/v2/processed/`, `evaluation/results/`, `evaluation/rules_only/` or `evaluation/RESULTS.md`. 

```
data/live/v2/raw/         drop the hidden v2 pack here
data/live/v2/processed/   hidden v2 output
data/live/v3/raw/         drop the version 3 files here
data/live/v3/processed/   version 3 output
```

**1. Hidden v2 pack.** Copy every given file into `data/live/v2/raw/`, then:

```sh
python3 src/cli.py run --live
```

This writes `data/live/v2/processed/reviews_v2.jsonl` and `data/live/v2/processed/report_v2.json`. If the pack includes `labelled_examples.jsonl`, score it with:

```sh
python3 evaluation/evaluate.py --live
```

That writes `evaluation/live/`, including `summary.json` and one report per repeat.

**2. Version 3.** Copy every given file into `data/live/v3/raw/`, then:

```sh
python3 src/cli.py run --live --from 2 --to 3
```

This writes `data/live/v3/processed/reviews_v3.jsonl` and `data/live/v3/processed/report_v3.json`. Carried reviews come from the live v2 run, not from the assessment pack.

```sh
python3 src/cli.py explain <claim_id> --live
python3 src/cli.py undo <claim_id> --reason "wrong asset" --live
python3 src/cli.py explain <claim_id> --live --from 2 --to 3
python3 src/cli.py undo <claim_id> --reason "wrong asset" --live --from 2 --to 3
```

**Automation.** The command is non-interactive, prints the JSON report to the terminal, and exits with code 2 on bad input or a model outage. Rerunning gives the same output, because model answers are cached. After an interruption, rerun the same command to resume.

## Layout

- `data/v2/raw/`, `data/v2/processed/`: version 2 input pack and output
- `data/live/v2/`, `data/live/v3/`: hidden demo packs and their output
- `src/cli.py`: commands and output files
- `src/store.py`: cache, run state, undo
- `evaluation/evaluate.py`: scoring and repeat-run statistics
- `evaluation/results/`, `evaluation/rules_only/`: saved assessment evaluation output
- `evaluation/live/`: live-demo evaluation output
- `evaluation/RESULTS.md`, `docs/architecture.md`, `docs/decision_note.md`, `docs/product_owner_reply.md`
