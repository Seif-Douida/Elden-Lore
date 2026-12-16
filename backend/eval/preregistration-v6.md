# Pre-registration: retrieval evaluation v2, revision 6 (M7a, the fresh holdout)

Written 2026-12-16 at 11:24 UTC. No routing, list, label or score on `eval/sets/holdout1.json`
existed at that time. This file is committed on its own, before the first holdout step.
Everything in `preregistration-v2.md` to `preregistration-v5.md` stands unless this file changes
it. `eval/score.py` and `eval/change.py` refuse to run while any of the five files is
uncommitted or modified, and every report names the commit of each.

## What is compared

- **Base: production as served today.**
  - Collection `elden_ring` (39,473 chunks).
  - Payloads `data_pipeline/data/embeddings_v2/payloads.jsonl`.
  - Arm `boost_actual`.
- **New: the M7a stack.**
  - **Corpus:** build `m7a_20261215`, with 4,295 pages and 41,876 chunks (`chunks.jsonl`
    sha256 `8037ead125dba548d35c1220b3913b8e0719939d885b0781d490f72479c0e625`).
    - It is loaded as the collection `elden_ring_m7a_20261215`.
    - Payloads: `data_pipeline/data/builds/m7a_20261215/embeddings/payloads.jsonl`.
    - It is the M4c build plus two tag fixes:
      - a section is tagged with the page its last heading names, unless that heading
        names more than 50 pages;
      - multi-word names of things match in any case.
    - Texts and vectors are identical to M4c's.
  - **Search:** production's filtered search to depth 40, plus an unfiltered search to depth
    40, with duplicate texts dropped.
    - The pool is ordered by the decision model's yes/no answer to "Does passage [P{i}] help
      answer the question?" (`gemini-decision-1`).
    - A passage without an answer ranks last. The pool is cut to k (8; 14 for summary and
      quest questions).
    - Arm `rr_fu40_dmyes_p0_actual`.
  - **Serving settings (not judged here):**
    - a 2-second limit;
    - an in-process budget of 40,000 estimated tokens a minute (`RERANK_TPM`), on the free
      tier;
    - today's order as the fallback.
- The router, prompts, generator, k, roster paths, embedder and Call 2 are unchanged.

## Holdout routing (recorded once)

- **Questions:** `eval/sets/holdout1.json` (40 questions, sha256
  `9ac476f268ce5181c96a7ffad6591b570e78773d261fa195bc1474717e7fe404`).
- **Router:** production's code, prompts, entity resolver and Call 2, with the settings of the
  saved `v2` routing (ruling of 2026-12-03):
  - `gemini-3.5-flash-lite` only, with a 20-second deadline;
  - a failed call is retried up to 3 times, 65 seconds apart;
  - calls start 5 seconds apart.
- **Gazetteer:** entities resolve against the shipping one,
  `data_pipeline/data/builds/m7a_20261215/gazetteer.json` (sha256
  `1bdd829e94f57840a42d544f2060283ee18cd66db2f6e069057d81b457177500`; it becomes
  `core/data/gazetteer.json` at rollout). The routing manifest records it.
- Both runs replay this one routing, so the difference is corpus and search only.

## Lists

- **Base:** `eval.lists` on `elden_ring`, with the holdout routing, depth 20.
- **New:**
  1. `eval.lists` on `elden_ring_m7a_20261215` with the same routing and depth, building the
     combined-40 pools.
  2. `eval.decision_rerank --pools fu40 --kinds yes`.
- **How the decision model runs:**
  - on `GOOGLE_API_KEY_EVAL`, paced, with no time limit and no budget, so v6 judges the order
    the model gives;
  - recorded once, because its answers are not fully repeatable.
  - A pool with every answer missing gets today's order, as when serving. The count of such
    pools is reported.
- **For the test gate:** the same two steps on `v2`'s `test` split, with the saved routing
  `eval/routing/20261203-1603/` (repeat 1).
  - Base: the M5a lists, `eval/runs/20261203-1652_baseline/`.

## Labels

1. **Holdout labels.**
   - The top 20 of both runs are pooled and graded into a new file,
     `eval/qrels/holdout1.jsonl`. The second run is graded with `--known`.
   - The grader is unchanged: `gemini-3.5-flash-lite`, thinking `low`, temperature 0, rubric
     v1, the same prompt, batching and text cap.
   - Grading runs on `GOOGLE_API_KEY`. The key is named here, never stored.
2. **Recheck.** Grading continues until judged@8 ≥ 0.95 in both runs. A seeded 10% of the new
   labels is re-graded into `eval/qrels/holdout1_recheck.jsonl`, and the grader's
   self-consistency on it is reported.
3. **Test-gate labels.**
   - New `test` pairs are graded into `eval/qrels/v2_m7a.jsonl`.
   - The final labels are `v2.jsonl`, `v2_m4.jsonl`, `v2_m4c.jsonl`, `v2_m7a.jsonl` and
     `v2_m7a_dm.jsonl`.
   - The maintainer's grades from `v2_audit2.jsonl`, `v2_m4_audit.jsonl` and
     `v2_m7a_dm_audit.jsonl` then replace the grader's. The last file holds `dev` pairs only.
4. **No other change.** No existing labels file is changed except by these appends.

## The maintainer's blind audit (before any holdout score)

- **The pairs.** The (question, section) pairs in exactly one run's top 8, over the holdout's
  passage questions (`eval.audit.discordant_pairs`). These are the pairs that decide the
  difference.
- **The draw.**
  - 100 pairs, drawn with seed 20261216.
  - Stratified by the grader's grade, about a third each where available (`eval.audit.sample`).
  - Shown in a shuffled order.
- **What the audit shows.** The question, the passage from the corpus of the run that listed
  it, and the grader's instructions word for word. It never shows a grade, a reason, a run or
  an arm.
- **Answers:** `eval/qrels/holdout1_audit.jsonl`.
- **No holdout score until the audit file is complete.** All 100 pairs must be answered; a skip
  counts as an answer.

## Primary rule (the holdout)

- **Population:** the holdout's 36 passage questions. Roster and no-retrieval questions are
  left out, as in v2.
- **Passes when all three hold:**
  - nDCG@8's paired 95% CI of new − base lies entirely above 0;
  - Recall@8 is not significantly worse: the CI's upper bound is ≥ 0;
  - judged@8 ≥ 0.95 in both runs.
- **Bootstrap:** 10,000 resamples of questions, seed 20261216.

## Test gate (as in v5)

- **Population:** `v2`'s 42 `test` passage questions, with the saved routing.
- **Compared:** the base's `boost_actual` against the new arm on the final collection.
- **Passes when:**
  - neither Recall@8 nor nDCG@8 is significantly worse;
  - judged@8 ≥ 0.95 in both runs.
- Same resampling and seed as the primary rule.

**v6 passes when the holdout rule and the test gate both pass** (`eval/change.py --holdout`).

## Primary verdict, sensitivity check and the audit read-out

- **Primary:** v6 on the final labels. The maintainer's grades replace the grader's where they
  exist.
- **Sensitivity check:** the same verdict on the grader's labels alone (`--grader-only`), with
  the maintainer-grader agreement (kappa).
- **If the two verdicts differ,** the primary stands and the difference is disclosed (design
  §6). This differs from v5, which sent such a case to the maintainer before reporting.
- **Reported only: the audit read-out.** The grader and the decision model are both Gemini, so
  part of a gain could be two models agreeing. The read-out uses the method of the `dev` audit
  of the decision model (`eval/dm_audit.py`):
  - agreement with the grader;
  - the grader's bias, measured as (grader − maintainer) on pairs only in the new top 8 minus
    the same on pairs only in the base top 8;
  - nDCG@8's gain on corrected grades: each unaudited pair gets the maintainer's mean grade
    for its cell (side and grader grade). This is the verdict on the maintainer's grades.
  - Each comes with a 95% CI.

## Latency and quota: not part of v6

- **The VM check (gate 3, 2026-12-15, on `elden_ring`):**
  - all 60 decision calls finished under the 2-second limit;
  - the decision call took 399 ms at the median, 564 ms at p95 and 649 ms at most.
- **The free-tier budget:** about 11,600 estimated tokens per question. That allows about 3.5
  reranked questions a minute; beyond that, a question gets today's order.
- v6 judges the reranked order. How often serving falls back is not measured here.
- **Reported only: the fallback order.** The new run's `boost_actual` (today's order on the
  final collection) against production on the holdout, with the same labels.

## Power, stated in advance

- **The spread on `dev`.** Per-question nDCG@8 differences between this arm and production
  have a standard deviation of 0.198 (83 `dev` passage questions; M4c's was 0.13-0.15).
- **The margin.** With 36 questions, the CI's half-width is about 0.065.
- **Pass rates for a true gain, by simulation:**
  - +0.10 passes about 86 times in 100;
  - +0.066 about half the time;
  - +0.05 about a third of the time.
- The `dev` gain (+0.21) was chosen on `dev`, so it overstates what the holdout should show.

## Disclosed forking paths

- **The sources.** They were chosen from an analysis that read `dev` and `test`, so `test` is
  not fresh. v5's `test` numbers were also read.
- **Chosen on `dev`:**
  - the scorer: the cross-encoders, then the decision model;
  - the pool: filtered 20 or 40, combined 40 or 80;
  - yes/no or graded answers;
  - the 2-second limit.
- **The blind `dev` audit of the decision model.** It was read before choosing the pool:
  - kappa 0.55;
  - the grader's bias on promoted against demoted pairs was not significant;
  - the corrected gain held for the combined 80, not for the filtered 40.
- **The two tag fixes.** They were chosen from `dev` reads in the data audit. They were then
  checked with `dev`'s keep rule:
  - neither metric significantly worse: nDCG@8 0.656 to 0.654, Recall@8 0.369 to 0.364;
  - the two best configurations re-run on the new collection.

  `dev`'s list and count questions were inspected, and nothing was changed for them.
- **Routing.** `dev` used the saved routing, recorded with the old gazetteer. The holdout uses
  the shipping gazetteer.
- **The holdout itself.**
  - Its questions were drafted by an agent and approved by the maintainer before M7a's design
    (commit `24a4c0d`).
  - Since then, only its structure was read, to write this file: 40 questions, all `test`;
    36 passage, 2 roster, 2 no-retrieval.
  - No holdout question was routed, listed, graded or scored.
- **The holdout is the clean check.**

## After the run

- No adjusting and re-running without the maintainer.
- **The findings go to the maintainer,** who decides.
- **If v6 passes,** two steps come before any rollout:
  1. An answer-level `eval.record` run with the reranker on, compared with the last recorded
     run.
  2. The maintainer's go.
- **If v6 fails,** production stays on `elden_ring` with the boost.
