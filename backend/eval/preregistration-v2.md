# Pre-registration: retrieval evaluation v2

Committed 2026-12-03, before the v2 question set, any relevance label or any score existed.
`eval/score.py` refuses to run while this file is uncommitted or modified, and writes the
commit it was read from into every run manifest. Changing a rule later means a new file
(`preregistration-v3.md`) in its own commit; reports then state both versions.

## What is measured

Retrieval only: whether the passages handed to the answer model contain the answer. Answer
quality, roster correctness (counts and lists built from page facets) and refusals are out of
scope here.

## Question set

- `eval/sets/v2.json`. Each question has a `kind`:
  - `passage`: the answer lives in passages. **Headline metrics are computed on these.**
  - `roster`: counts, lists, superlatives. Scored with the same metrics, reported as their own
    slice, no rule depends on them.
  - `no_retrieval`: off-topic, prompt injection, arithmetic. Only routing accuracy is reported.
- Each question has gold routing (`needs_retrieval`, `entity_focus`, `intent`,
  `enumerate_group`), reviewed by the maintainer. The set is committed before the router is
  recorded on it. A later correction is logged in the set's `changelog` with its reason; run
  manifests record the set's sha256.
- Split: stratified by `kind` × gold `intent`, seed 20261203, about 2/3 `dev` and 1/3 `test`.
  **Every rule below is judged on `dev`.** `test` is reported at the end of a milestone only.

## Routing

The production router is recorded once per question (repeat 1) and saved; every retrieval setup
replays that saved decision, so no LLM runs while scoring. Repeats 2 and 3, if recorded, are
descriptive only (decision flip rate, spread of the metrics).

- `actual` routing = the saved repeat-1 decision.
- `oracle` routing = the same decision with `needs_retrieval`, `entity_focus`, `intent` and
  `enumerate_group` replaced by gold.

## Retrieval setups (arms), each ranked to depth 20

| arm | definition |
| --- | --- |
| `vector` | the question as typed (no history), vector search only: no filters, no boosts |
| `filters` | production filter logic and fallbacks on the routed decision, no boosts (no intent, diversity or subject boost) |
| `boost` | production retrieval as served |
| `rerank` | `filters` at depth 40, re-scored by `cross-encoder/ms-marco-MiniLM-L-6-v2` at revision `c5ee24cb16019beea0893ab7796b1df96625c6b8`, top 20 |

`filters`, `boost` and `rerank` run with both `actual` and `oracle` routing; `vector` has no
routing. The reranker exists only in `eval/` and never reaches the server.

## Units

A section is (page url, section heading); its text is its chunks' `raw_text` in point order,
whitespace collapsed. **A unit is every section with the same text (sha1).** Identical text
repeated across pages (an item description on every page that drops it) is one unit with one
label. A ranked chunk list becomes a unit list; a unit counts once, at its first rank.

## Relevance labels

- Pool per question: the union of units in the top 20 of the 7 lists (3 arms × 2 routings +
  `vector`).
- Grader: `gemini-3.5-flash-lite`, temperature 0, one model for every label of a qrels version.
  Its thinking level is set on a 10-question trial before grading; trial labels are discarded.
  Batches of at most 25 units, order shuffled with seed 20261203, the arm that found a unit is
  never shown. Text is capped at 6,000 characters and marked when truncated.
- **Rubric v1** (the grader prompt uses this text verbatim):
  - **2**: the text states the answer or a necessary part of it (for a multi-part question,
    one part counts; for a count or list question, a section that lists or counts them).
  - **1**: on topic and useful background, but the answer isn't in it.
  - **0**: not useful for this question.
- Self-consistency: a random 10% of labels is re-graded in a new order; agreement is reported.
- Audit: the maintainer grades about 200 units blind (the grader's grade is never shown),
  sampled with seed 20261203 and stratified by the grader's grade (about a third each, as
  available). The maintainer's grade replaces the grader's on every audited unit.

## Metrics

Computed per question on the top k chunks, k ∈ {5, 8}; unlabelled units count as grade 0.

- **Recall@k**: distinct grade-2 units in the top k / grade-2 units labelled for the question.
- **Precision@k**: chunks in the top k whose unit is grade ≥ 1 / chunks returned (at most k).
- **nDCG@k**: gain = grade (0, 1, 2), discount log2(rank + 1), repeat chunks of a unit gain 0;
  the ideal ranking uses every labelled unit of the question.
- **MRR@k**: 1 / rank of the first chunk whose unit is grade 2, 0 if none in the top k.
- **judged@k**: share of distinct units in the top k that carry a label.
- Exclusions: a question with no grade-2 unit in its pool is left out of Recall and MRR; one
  with no grade ≥ 1 unit is left out of nDCG. Both are listed in the report ("no answer in
  pool", a corpus-gap signal).
- A question routed `needs_retrieval = false` by mistake returns nothing and scores 0.
- Confidence intervals: 10,000 bootstrap resamples of questions, seed 20261203, 95% percentile
  intervals. A difference between two arms or two runs is **paired** (the same resampled
  questions for both).

## Rules

Main comparison population: `dev` split, `passage` questions, `actual` routing, nDCG@8.

- **G (grader is trusted):** quadratic-weighted Cohen's kappa between the maintainer and the
  grader on the audit ≥ 0.60 (point estimate; its CI is reported). Below that: revise the
  rubric (as v2), regrade every unit, audit a fresh 100. No scored run is reported as validated
  until G passes; if it fails twice, the maintainer decides how to proceed.
- **H1 (filters earn their place):** `filters − vector`: the CI's lower bound > 0.
- **H2 (the additive boost):** `boost − filters`, the first verdict that applies:
  "helps" if the lower bound is > 0; "hurts" if the upper bound is < 0 (the boost is then
  reopened for the maintainer); "harmless" if the lower bound is > −0.02; otherwise
  "inconclusive".
- **H3 (no reranker):** `rerank − boost`: lower bound > 0 → the "no neural reranker" decision
  is reopened for the maintainer; otherwise it stands.
- **Routing cost:** `oracle − actual` for each arm, reported, no rule.
- **C (change rule, from M4 on):** a change to the corpus or retrieval passes when, on `dev`,
  saved actual routing and the production arm: Recall@8 and nDCG@8 are not significantly worse
  (the paired CI is not entirely below 0), no point estimate drops by more than 0.02, the slice
  the change targets (named in its PR before the run) improves, and judged@8 ≥ 95% in both runs
  (otherwise the new units are graded first, same grader and rubric).
