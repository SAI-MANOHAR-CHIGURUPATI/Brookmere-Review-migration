# Architecture

This tool moves engineers' answers (`confirmed` or `rejected`) from claims made by an older version of the extraction pipeline to the matching claims from a newer version. It is a Python command-line program. Fixed rules decide the clear cases. The `gpt-oss-120b` model, called over a hosted API, helps with two jobs: reading reworded claims and proposing predicate renames that the changelog parser misses.

## The big picture

Read from top to bottom. `src/cli.py` runs the steps in order. Dashed arrows are optional paths. The file names are for the move from version 1 to version 2.

```mermaid
flowchart TD
    caller(["Person or pipeline runs<br/>python3 src/cli.py run"])

    subgraph inputs["Input files in data/v2/raw/"]
        claims[("Old and new claims<br/>claims_v1.jsonl, claims_v2.jsonl")]
        reviews[("Engineers' answers<br/>reviews_v1.jsonl")]
        docs[("Documents and equipment lists<br/>sources.jsonl, assets.csv, asset_renames.csv")]
        log[("Changelog<br/>pipeline_changelog_v2.md")]
    end

    previous[("Output of the previous run<br/>used for version 3")]

    subgraph tool["The tool, run by src/cli.py"]
        load["1. Load and check the files<br/>data.py"]
        norm["2. Resolve asset names and find supporting text<br/>data.py"]
        vocab["3. Map renamed predicates<br/>vocab.py"]
        rules["4. Group by region and document,<br/>then apply the rules<br/>engine.py"]
        judge["5. Judge reworded claims,<br/>3 votes each<br/>engine.py"]
        build["6. Build rows with reason,<br/>evidence and history<br/>engine.py"]
        save["7. Save the run, leave out undone answers<br/>and write reviews_v2.jsonl<br/>store.py"]
    end

    subgraph model["Model access"]
        client["Model client<br/>llm.py, prompts.py"]
        api(["Hosted gpt-oss-120b<br/>OpenAI-compatible API"])
    end

    db[(".cache/state.sqlite<br/>cached answers, runs, undos")]
    out[("data/v2/processed/reviews_v2.jsonl<br/>carried and queued answers")]
    undo["Engineer undoes an answer<br/>src/cli.py undo"]
    explain["Look up evidence<br/>src/cli.py explain"]
    stop(["Stop with exit code 2"])

    caller --> load
    inputs --> load
    previous -.-> load
    load -->|missing files, unreadable pack,<br/>or more than 20% of claims invalid| stop
    load -->|files accepted| norm --> vocab --> rules
    rules -->|reworded claims that pass the checks| judge
    rules -->|decided by rules| build
    judge --> build
    build --> save

    vocab -.->|unclear renames| client
    judge <--> client
    client <--> api
    client <-->|cache| db
    api -->|unreachable after retries| stop

    save --> db
    save --> out
    undo --> db
    db --> explain
```

`undo` also rewrites `reviews_v2.jsonl` straight away. A pack that cannot be processed safely, or an unreachable model, stops the run with exit code 2. A few invalid rows are kept aside: a matching claim is queued, and a reviewed claim that no longer loads is dropped.

## Following two claims

The first example is in the current `data/v2/processed/reviews_v2.jsonl`. That saved file is a `--no-llm` run: 223 carries and 45 queues. The second example is the same crew-chat pair; with the model on, it is the kind of pair step 5 judges. In the current saved file it is queued, because the model was off.

**Decided by rules.** Work order `WO-RH-0016` has the old claim `P-17 fixed_by 'cleared impeller'` and the new claim `RH-PMP-017 remediated_by 'cleared impeller'`.

1. Step 2 follows `asset_renames.csv` and turns `P-17` into `RH-PMP-017`.
2. Step 3 reads the changelog and turns `fixed_by` into `remediated_by`.
3. Step 4 finds that the claims are now identical and the supporting text is unchanged, so `confirmed` is carried.

**Decided with the model.** Crew chat `CH-KO-0003` has the old claim `P9 failure_mode 'trippd on o/c'` and the new claim `P-09 failure_mode 'tripped on overcurrent'`.

1. Step 2 reads the informal id `P9` as `P-09`.
2. Step 4 pairs the claims because they share the asset, predicate and supporting text. The wording differs and every safety check passes.
3. With the model on, step 5 asks the model three times. A carry needs three `same` votes, and those votes are saved as evidence.

## How renamed predicates are mapped

This is step 3, in `map_predicates` in `src/vocab.py`. It looks at predicates that disappeared and predicates that are new.

```mermaid
flowchart TD
    start(["Disappeared and new predicates"]) --> manual["Apply any --alias old=new"]
    manual --> parse["Read explicit renames in the changelog,<br/>such as 'a is now b'"]
    parse --> left{"Are there still disappeared<br/>and new predicates?"}
    left -->|yes, model on| ask["Ask the model 3 times"]
    ask --> ok{"All 3 agree, and at least 3 claims<br/>and 60% of the overlap support it?"}
    ok -->|yes| apply["Apply the mapping"]
    ok -->|no| unmapped["Leave unmapped and report it"]
    left -->|yes, model off| unmapped
    left -->|no| done(["Continue to step 4"])
    apply --> done
    unmapped --> done
```

A changelog rename is skipped when the data points more strongly to a different one. Overlap means the two predicates describe the same region, document, asset and object.

## How a decision is made

This is what happens inside steps 4 to 6 for the claims of one document in one region. Documents with no reviewed claims are skipped.

```mermaid
flowchart TD
    start(["Old and new claims in the same<br/>region and document"]) --> same{"Identical asset,<br/>predicate and object?"}

    same -->|yes| exact{"One-to-one, same polarity,<br/>unchanged text, valid input?"}
    exact -->|yes| carry["Carry"]
    exact -->|no| queue["Queue"]

    same -->|no| pair{"Same asset and predicate,<br/>compatible evidence?"}
    pair -->|"no, but same text has a changed<br/>asset or unmapped predicate"| queue
    pair -->|no other match| drop["Drop and log"]
    pair -->|yes| guard{"Any guard tripped?<br/>Split, merge, polarity, edited text,<br/>numbers, hedging, injected instructions,<br/>more than 5 candidates, model off"}
    guard -->|yes| queue
    guard -->|no| votes["Ask the model 3 times"]

    votes --> verdict{"Do all 3 votes agree?"}
    verdict -->|same, only one candidate left| carry
    verdict -->|unrelated| drop
    verdict -->|anything else| queue
```

- The model sees the claims and their supporting text. It never sees the engineer's decision.
- Candidate order is reversed on alternate votes, and up to four groups are judged in parallel by default.
- If one candidate in a group trips a guard, the whole group is queued.
- If a carry and a queued match land on the same new claim, the claim is queued.
- Rows are written only for claims an engineer reviewed. A final check stops the run if a carry would cross regions.

## How the model is called

```mermaid
flowchart TD
    ask(["Request from vocab.py or engine.py"]) --> hit{"Answer in<br/>the cache?"}
    hit -->|yes| done(["Return the answer"])
    hit -->|no| api["Call the API"]
    api -->|rate limit or temporary error| retry["Slow down and retry"]
    retry --> api
    retry -->|still failing| stop["Stop with exit code 2.<br/>Rerun to resume"]
    api --> valid{"Valid JSON in<br/>the expected shape?"}
    valid -->|no, up to 3 attempts| api
    valid -->|yes| store["Save to the cache"]
    valid -->|still invalid| empty["Save an empty answer,<br/>treated as unsure"]
    store --> done
    empty --> done
```

Each answer is cached as soon as it arrives, so a rerun gives the same output and an interrupted run picks up where it stopped. The provider is chosen from the API key in `.env`. With `--no-llm`, this whole part is switched off and reworded claims go to the queue.

## Undo

`src/cli.py undo` records the undo in `.cache/state.sqlite` and rewrites `data/v2/processed/reviews_v2.jsonl` without that answer. Later runs read the same record, so the undo stays in place. `src/cli.py explain` reads the saved run, which still holds the original row.

## Going to version 3

Version 3 is a live-demo hop. Put the hidden v2 pack in `data/live/v2/raw/` and run `python3 src/cli.py run --live`. Then put the version 3 files in `data/live/v3/raw/` and run `python3 src/cli.py run --live --from 2 --to 3`. The second run picks up carried reviews from `data/live/v2/processed/`.

```mermaid
flowchart LR
    hidden[("hidden v2 pack")] --> run1["python3 src/cli.py run --live"]
    run1 --> v2[("data/live/v2/processed/reviews_v2.jsonl")]
    v2 -->|carried answers only| run2["python3 src/cli.py run --live<br/>--from 2 --to 3"]
    run2 --> v3[("data/live/v3/processed/reviews_v3.jsonl")]
```

Each carried answer keeps a `provenance` record with the original claim, the reviewer and every step since. Queued and undone answers are not passed on. `undo` and `explain` default to versions 1 and 2, so pass `--live --from 2 --to 3` for version 3. Those runs keep their own cache in `.cache/live/`. Live scoring writes `evaluation/live/`. The saved assessment files in `evaluation/results/`, `evaluation/rules_only/` and `evaluation/RESULTS.md` stay as they are.

## Checking that it works

```mermaid
flowchart LR
    raw[("Input files")] --> run["evaluation/evaluate.py<br/>runs the pipeline several times,<br/>each with an empty cache"]
    run --> score["Score and summarise<br/>evaluation/evaluate.py"]
    labels[("labelled_examples.jsonl<br/>40 hand-checked examples")] --> score
    score --> results[("evaluation/results/<br/>per-run output and summary.json")]
```

Only `evaluate` reads the hand-checked examples. The summary covers correct, wrong and lost carries, queue size, agreement between runs, and cost and time per 1,000 claims. The tests in `tests/test_pipeline.py` use a fake model.

## Where to look in the code

Migration code is in `src/`. Scoring is in `evaluation/evaluate.py`.

| Job | File | Functions |
| --- | --- | --- |
| Start the run and handle commands | `src/cli.py` | `main`, `execute`, `cmd_run` |
| Read and check files | `src/data.py` | `Files`, `load_pack`, `load_reviews` |
| Resolve asset names and find supporting text | `src/data.py` | `Assets`, `prepare` |
| Map renamed predicates | `src/vocab.py` | `map_predicates`, `parse_changelog` |
| Apply the rules | `src/engine.py` | `match_doc`, `rule_group`, `blocker`, `llm_blocker` |
| Judge with the model | `src/engine.py` | `judge`, `settle` |
| Build the output | `src/engine.py` | `output`, `evidence` |
| Call the model | `src/llm.py`, `src/prompts.py` | `config_from_env`, `LLM.ask` |
| Save state, undo and publish | `src/store.py` | `save_run`, `undo`, `publish` |
| Evaluate | `evaluation/evaluate.py` | `main`, `score`, `per_1000`, `aggregate` |
