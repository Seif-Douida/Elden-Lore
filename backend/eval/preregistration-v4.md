# Pre-registration: retrieval evaluation v2, revision 4 (the M4 corpus)

Written 2026-12-05 at 12:24 UTC, before any list, label or score on the new corpus existed. It
is committed on its own, before the first scored step. This file adds only what is listed
below; everything else in `preregistration-v2.md` and `preregistration-v3.md` stands.
`eval/score.py` and `eval/change.py` refuse to run while any of the three files is uncommitted
or modified, and every report names the commit of each.

## What changes

The corpus. M4 rebuilds every passage from the cached wiki pages (the June 2026 HTML cache;
nothing is fetched):

- build `m4_20261204b`: 4,294 pages, 41,827 chunks (`chunks.jsonl` sha256
  `e2d45af1cafdfa732c53e5c7cc53e60195612c23ea1b8943478945462c742d4d`), embedded with the same
  model and revision as today's corpus (`BAAI/bge-base-en-v1.5` at `a5beb1e`);
- loaded as the collection `elden_ring_m4_20261204b`, beside today's `elden_ring`
  (39,473 chunks).

The retriever, router, prompts, arms and depth stay as in v2, except the F1 fix below, which
does not touch the production arm.

## Rule C, made exact

Rule C as written in v2. Its open terms are fixed here:

- **Population:** `dev` passage questions, the saved actual routing
  (`eval/routing/20261203-1603/`, repeat 1), the production arm `boost_actual`.
- **Baseline:** the M5a lists, `eval/runs/20261203-1652_baseline/`. **New:** lists on
  `elden_ring_m4_20261204b` with the same saved routing, arms and depth 20.
- **Not significantly worse:** for Recall@8 and nDCG@8, the paired 95% CI of new − baseline
  (10,000 bootstrap resamples of questions, seed 20261203) is not entirely below 0.
- **No point estimate drops by more than 0.02:** new − baseline ≥ −0.02 for Recall@8 and
  nDCG@8.
- **The target slice improves:** the slice is all `dev` passage questions, because M4 rebuilds
  every chunk. "Improves" means the new run's nDCG@8 point estimate is above the baseline's.
  Whether the gain is significant (the paired CI entirely above 0) is reported separately; no
  rule depends on it.
- **judged@8 ≥ 0.95 in both runs:** the mean, over the population, of the share of distinct
  units in the top 8 that carry a label.
- **Pass** = all four. Reported beside them, with no rule: nDCG@8 per gold intent and on the
  DLC slice (the `dlc` tag), with paired CIs.

## Labels: one grown set

1. Both runs are scored against the same labels, so they share the nDCG ideal and the Recall
   denominator.
2. A unit is a section's text: a section whose text is unchanged keeps its id and its label.
   New units in the new run's lists are graded into a new file, `eval/qrels/v2_m4.jsonl`, with
   the same grader (`gemini-3.5-flash-lite`, thinking `low`, temperature 0), rubric v1, prompt,
   batching and text cap as `v2.jsonl`. `v2.jsonl`, `v2_audit.jsonl`, `v2_audit2.jsonl` and
   `v2_recheck.jsonl` are not modified.
3. Grading continues until judged@8 ≥ 0.95 in both runs (rule C's own condition: the new units
   are graded first). A seeded 10% of the new labels is re-graded into
   `eval/qrels/v2_m4_recheck.jsonl`, and the grader's self-consistency on it is reported.
4. Final labels: `v2.jsonl`, then `v2_m4.jsonl`; then the maintainer's grades replace the
   grader's, first from the second audit (`v2_audit2.jsonl`, as in v3), then from the spot
   audit below. The first audit stays a record, as in v3.
5. The baseline is re-scored on this grown set. M5a's published numbers stay as published; the
   M4 report shows both.

## Spot audit (no rule)

- 60 (question, unit) pairs, drawn only from units that exist in the new corpus and not in
  today's, stratified by the grader's grade (about a third each), seed 20261203, shown in a
  shuffled order with the grader's instructions word for word and without the grader's grade or
  reason (`eval/qrels/v2_m4_audit.jsonl`).
- The maintainer's grades replace the grader's on those units.
- The quadratic-weighted kappa and its CI are reported. No rule depends on them.

## Primary verdict and a sensitivity check

- **Primary:** rule C on the final labels above.
- **Sensitivity check:** the same comparison on the grader's labels alone, without any audit
  grade.
- If the two verdicts differ, the findings go to the maintainer, who decides. Neither is
  reported as the result until then.

## The F1 fix

M5a found that the arms without a boost could rank fewer than 20 units: the retriever fetched
only 20 chunks and then removed duplicate passages. From this revision every retrieval fetches
40 chunks before cutting to the depth. This changes the `vector` and `filters` arms only: the
production arm already fetched 40 (it applies the diversity penalty), and `rerank` already
ranks `filters` at depth 40. Rule C compares `boost_actual` lists, so the M5a baseline lists
stay valid for it. H1, H2 and H3 on the new corpus use lists with the fix; M5a's used lists
without it.

## Also reported (no rule)

- H1, H2 and H3 on the new corpus, with v2's definitions, as input for the maintainer's
  reranker decision.
- The build report's roster counts against today's corpus: equal except Incantations
  138 → 143 and Armor 884 → 886.
- The `test` split, once, after the `dev` verdict.
- A fresh routing recording of the 144 questions with the gazetteer rebuilt from the new
  corpus: how many decisions change, and the `boost` arm's metrics on that routing. The saved
  routing stays the routing of record.

## Known before the run

- The new corpus keeps every entity name the saved routing uses that today's corpus carries
  (the build report checks this: invariant `routing_vocab`, passed). One name needed a build
  rule: a link to an uncached page becomes an alias of the one cached page whose title has the
  same words in another order. In this cache its only effect is "Castle Redmane" → Redmane
  Castle, the name in the saved routing of `user_redmane_items` (a `test` question). The rule
  was added during M4a because that routing needed it; the maintainer approved it on
  2026-12-05.

## After the run

No adjusting and re-running without the maintainer. If rule C fails, or the two verdicts
differ, the findings go to the maintainer, who decides.
