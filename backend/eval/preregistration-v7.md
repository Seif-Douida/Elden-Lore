# Pre-registration: retrieval evaluation v2, revision 7 (decision model 2 against 1)

Written 2026-12-23. No evaluation question had been sent to `gemini-decision-2` at that time.
This file is committed before the first run. Everything in `preregistration-v2.md` to
`preregistration-v6.md` stands unless this file changes it. `eval/score.py`, `eval/change.py` and
`eval/model_swap.py` refuse to score while any of the six files is uncommitted or modified.

## The question

Production ranks the retrieved passages with `gemini-decision-1`. Google released
`gemini-decision-2` on 2026-12-15 and claims higher accuracy and lower latency at the same price.
Should production switch?

## What is compared

- **Base:** `gemini-decision-1`, arm `rr_fu40_dmyes_p0_actual`.
- **New:** `gemini-decision-2`, arm `rr_fu40_dm2yes_p0_actual`.
- **Only the model name changes.** Both get the same request for the same pool on the same day:
  - the pool is production's: filtered search to depth 40 plus unfiltered search to depth 40;
  - one yes/no question per passage, "Does passage [P{i}] help answer the question?";
  - passages are ranked by the probability of a yes, and one without an answer ranks last.
- **Unchanged:** the router, including its own `gemini-decision-1` call; the prompts, generator,
  embedder and number of passages kept.
- Production does not change during the test.

## Questions

All 162 passage questions already used for M7a, judged together and also shown per set:

| Set | Questions | Source run (routing and pools) |
| --- | --- | --- |
| `v2`, `dev` | 84 | `20261215-1309_m7a_t7_dev` |
| `v2`, `test` | 42 | `20261216-1143_m7a_test_new` |
| `holdout1` | 36 | `20261216-1141_m7a_holdout_new` |

The collection is `elden_ring_m7a_20261215`, which the saved runs and labels belong to. Production
serves `elden_ring_m7a_20261220`. The two differ only on armor-set pages: the text of 156 set
sections, and the weight tag on 937 passages.

## The run

- `eval.decision_rerank --pools fu40 --kinds yes --passage-only
  --models gemini-decision-1,gemini-decision-2`, once per set.
- Each question goes to both models back to back. The model asked first alternates.
- It runs from the laptop on `GOOGLE_API_KEY_EVAL`, with one warm connection per model.
- Each model is paced to 45,000 tokens a minute, because Google lists the free limits per model.
  If the limits turn out to be shared, the run resumes with `--shared-budget`.
- A failed call is retried and the failure is counted. If the retries run out, the run stops and
  resumes later. No question is dropped.
- The answers are recorded once. Nothing is re-run to get a better result.

## Labels

1. The top 20 of both arms is graded where no label exists yet, into new files:
   `qrels/v2_m7b.jsonl` and `qrels/holdout1_m7b.jsonl`.
2. The grader is unchanged: `gemini-3.5-flash-lite`, thinking `low`, temperature 0, rubric v1. It
   runs on `GOOGLE_API_KEY`.
3. A seeded 10% of each new file is graded again, and the self-consistency is reported.
4. No existing labels file is changed.

## The maintainer's blind audit, before any score

- **Pairs:** 60 (question, passage) pairs that are in only one model's top 8. Half are only in
  decision 2's and half only in decision 1's. If one side has fewer than 30, all of them are taken.
- **Draw:** each half is spread over the grader's grades. The seed is 20261223. Pairs audited in an
  earlier round are left out.
- **Question asked, yes or no:** "Does this passage state the answer to the question, or a
  necessary part of it?" This is the rubric's line for a 2. The audit is yes/no because the
  maintainer's earlier grades were reliable on that line, and less so between 0 and 1.
- **What is hidden:** the model, the side, the grade and its reason.
- **Effect on the labels:**
  - "yes" makes the pair a 2;
  - "no" on a 2 makes it a 1;
  - "no" on a 0 or 1 changes nothing.
- No score is computed until all pairs are answered. A skip counts as an answer.

## The quality rule

Population: the 162 questions together. Paired 95% bootstrap interval of decision 2 minus decision
1, 10,000 resamples of questions, seed 20261223.

| Result | Condition |
| --- | --- |
| Better | nDCG@8's interval lies above 0 |
| Level | not better, but nDCG@8's lower bound is above -0.02 |
| Keep decision 1 | anything else |

- "Better" and "level" also need Recall@8 not to be significantly worse: its upper bound is at
  least 0. Otherwise the result is "keep decision 1".
- judged@8 must be at least 0.95 for both models. Otherwise there is no verdict and grading
  continues.
- A question with no relevant passage in the labels has no nDCG@8 and is left out for both models.

## The decision

| Quality | Decision |
| --- | --- |
| Better | Switch, if decision 2 stays within the time limit on the VM |
| Level | Switch only if decision 2 is within the time limit and also faster on the VM |
| Keep decision 1 | No switch, and no VM check |

## The VM check, only if quality is "better" or "level"

- 60 `dev` questions, the same as in M7a's VM check, on the production key and the served
  collection. Each goes to both models back to back, and the model asked first alternates.
- **Within the time limit:** at most 3 of decision 2's 60 requests fail or take over 2 seconds.
- **Faster:** the median of the per-question time differences (decision 2 minus decision 1) has a
  95% bootstrap interval entirely below 0.
- The bench tool measures one model today. The two-model option is added only if this step is
  reached, without changing these definitions.

## Reported only

- Each set separately.
- The quality rule on the grader's labels alone. If it differs from the primary result, the
  primary stands and the difference is stated.
- The audit's agreement with the grader, on each side.
- Decision 1 today against its own M7a run, which shows how much one model moves between runs.
- Laptop latency for both models: median, 95th percentile, maximum and failed tries.

## Power, stated in advance

Simulated for 162 questions. The spread of the per-question differences is a guess from two
earlier `dev` comparisons: 0.07 for the same model with another wording, 0.15 for the same model
with another pool.

| Spread | True gain | Chance of "better" | Chance that a loss over 0.02 is ruled out |
| --- | --- | --- | --- |
| 0.08 | +0.02 | 89% | 100% |
| 0.08 | 0 | 2% | 89% |
| 0.10 | +0.02 | 72% | 100% |
| 0.10 | 0 | 3% | 72% |
| 0.15 | +0.02 | 39% | 92% |
| 0.15 | 0 | 3% | 39% |

A small true gain can therefore end as "level", or as "keep decision 1" if the spread is large.

## Disclosed

- **The questions are not fresh.** `dev` chose the pool, the wording and the reranker. `test` and
  the holdout were each used once to approve them. All of those choices were made with decision 1,
  so any advantage from them goes to decision 1.
- **The labels were collected around decision 1's lists.** Grading decision 2's new passages
  corrects this for the top 20.
- **The grader and both decision models are Google's.** The blind audit is the check on that.
- **Seen before writing this file:**
  - three made-up requests of 80 passages to each model. Both ranked the planted passage first.
    Decision 1 took 405, 359 and 363 ms, and decision 2 took 464, 462 and 602 ms;
  - decision 1's saved scores and results from M7a;
  - a dry run of the tooling on a fake API. It replayed decision 1's saved answers and used
    invented ones for decision 2. Decision 1's lists matched M7a's on all 162 questions.

## After the run

- The findings go to the maintainer, who decides on any switch.
- Nothing is adjusted and re-run without the maintainer.
- A switch would be its own change: the model name in `core/dm_reranker.py`, tested end to end
  before it is deployed.
