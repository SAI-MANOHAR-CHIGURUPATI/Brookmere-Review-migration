# Evaluation

## Scoring

The labels say how claims relate. This tool maps them to expected actions:

| Label | Expected action |
|---|---|
| `same`, reviewed | carry |
| `split`, `merged`, `meaning_changed`, reviewed | queue |
| `no_counterpart`, or never reviewed | no row |

A carry is wrong if it lands on an unexpected target or has the wrong decision. A review is lost if a carry was expected and did not happen. The pipeline never reads the labels.

## Rules only (`--no-llm`)

Measured on the 40 labelled examples. Raw output is in `rules_only/`.

| Metric | Value |
|---|---|
| Carried correctly | 21 of 22 |
| Carried wrongly | 0 |
| Lost | 1 (queued crew-chat paraphrase) |
| Queued as expected | 6 of 6 |
| No action as expected | 12 of 12 |
| Whole pack: carried / queued / dropped | 223 / 45 / 4 |
| Time per 1,000 claims | about 0.04 s |
| Cost per 1,000 claims | $0 |

The 17 queued crew-chat pairs are the ones the model judges, which is 51 calls at three samples each.

## With gpt-oss-120b

One independent run through Groq on 2026-12-31. Raw output is in `results/`: `run1_output.jsonl`, `run1_examples.jsonl`, `run1_report.json` and `summary.json`. The copy of `data/v2/processed/reviews_v2.jsonl` currently on disk is a later `--no-llm` run: 223 carried, 45 queued, 4 dropped.

| Metric | Value |
|---|---|
| Carried correctly | 22 of 22 |
| Carried wrongly | 0 |
| Lost | 0 |
| Queued as expected | 6 of 6 |
| No action as expected | 12 of 12 |
| Whole pack: carried / queued / dropped | 238 / 30 / 4 |
| Model decisions | 15 carried, 2 queued |
| Model calls / tokens | 51 / 29,258 |
| Model calls / tokens per 1,000 claims | 137.5 / 78,863 |
| Wall time | 355.291 s (957.66 s per 1,000 claims) |
| Estimated cost | $0.0109 ($0.0293 per 1,000 claims) at $0.33 / $0.71 per 1M tokens |

- The one labelled `same` pair that reached the model was crew chat `CH-RH-0004`: `cavitatn noise v loud` to `cavitation noise`. It carried with three `same` votes.
- Both model-queued pairs were the same wording, on `CH-RH-0007` and `CH-KO-0002`. Samples split between `same` and `split`. Four other pairs with that wording carried.
- All 51 answers left out the `reason` field.

`evaluate.py --repeats 5` starts each repeat with an empty cache, so every repeat calls the model again. One evaluation run uses 51 requests. A second independent Groq run was started after the first. Groq then returned HTTP 429: on-demand requests per day for `openai/gpt-oss-120b`, limit 100, used 100. After that, the account released about one request every 14 minutes. That is enough to keep a run alive, and not enough to finish four more independent 51-call repeats in one sitting. No second-run output was written, so repeat-run agreement is not reported.

To measure repeated runs after the daily cap resets:

```sh
python3 evaluation/evaluate.py --repeats 5
python3 evaluation/evaluate.py --repeats 3 --skip-changelog-parser --results evaluation/results_llm_vocab
```

Each repeat starts with an empty cache. `summary.json` reports the mean, minimum and maximum of every metric, the share of targets on which all runs agree, and cost and time per 1,000 claims. The second command hides the changelog from the parser so the model has to infer the predicate renames. That parser-off check was not rerun for this write-up.

## Limits

- The rules were written after reading this data, so these scores are optimistic.
- Only one labelled `same` pair reaches the model. To judge the model properly, label more reworded pairs, including near misses that should not carry.
- Zero errors in 22 carries is still consistent with an error rate of roughly 14% (rule of three).
- One Groq run is not a stability measurement. The model is sampled at temperature 0.6, so later independent runs can disagree on the queued crew-chat pairs.
