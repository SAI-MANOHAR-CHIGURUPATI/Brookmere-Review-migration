# Decision note

## Choices

- **Rules first, model second.** Most claims match exactly once assets and predicates are normalised. Rules handle those for free and are easy to audit.
- **Why a model.** Crew-chat shorthand and reworded objects cannot be listed in advance, and a future changelog may describe renames in free text. A fixed phrase table only covers wording already seen.
- **Why gpt-oss-120b.** It is an open-weight model served by several low-cost providers and can also run locally. The client speaks the OpenAI-compatible API, so switching provider is a config change.
- **The model has narrow authority.** It only classifies pairs that passed the rules. It never sees the engineer's decision, so it cannot be talked into confirming anything. A carry needs three agreeing samples.
- **Cached answers.** Each answer is stored in SQLite as soon as it arrives. Reruns are identical and an interrupted run resumes.
- **Splits, merges and changed meanings are queued.** A verdict on a combined claim does not say which part the engineer meant.
- **Extraction confidence is ignored.** The labelled `same` chat example has confidence 0.41, so a threshold would discard good matches.
- **Provenance travels with the review.** Each carry records the original claim, reviewer and every hop.

## Rejected

- **Model for every claim:** slower, costlier and harder to explain, with no gain on exact matches.
- **Hand-written phrase tables:** they break on unseen wording.
- **Embeddings with a similarity threshold:** "seal leak" and "no seal leak" score as similar.
- **Inferring renames from overlap alone:** one wrong mapping affects every claim with that predicate.

## Risks, highest first

1. The model accepts a subtle change in meaning. Unanimity reduces noise but not a consistent misreading.
2. The model's accuracy is barely measured. One labelled example reaches it.
3. A correction elsewhere in a document can change a claim's meaning while its own sentence stays the same.
4. A wrong predicate mapping spreads widely. Overlap checks reduce this risk.
5. The keyword guards for negation, hedging and injected instructions are incomplete.
6. Renamed document ids or regions silently drop reviews. Those claims get no row in `reviews_vN.jsonl`.
7. A hosted API may cost money or be unavailable. `--no-llm` still works and queues more.
8. Queued items do not continue to the next version unless an engineer reviews them.
