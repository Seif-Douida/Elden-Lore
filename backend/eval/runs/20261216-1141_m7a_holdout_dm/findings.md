# M7a search on the holdout under v6: findings

M7a's search (the final corpus `elden_ring_m7a_20261215`, 41,876 chunks; filtered@40 +
unfiltered@40 deduplicated, reranked by the decision model `gemini-decision-1` asked yes/no;
arm `rr_fu40_dmyes_p0_actual`) was compared with production (`elden_ring`, 39,473 chunks,
`boost_actual`) under [preregistration-v6.md](../../preregistration-v6.md).
**v6 passes on both label sets.** The maintainer decides what follows (see "Next").
The generated reports are [change/change.md](change/change.md) (primary),
[change_grader_only/change.md](change_grader_only/change.md) (sensitivity) and
[change_fallback/change.md](change_fallback/change.md) (fallback order, reported only).

## Runs

- Routing: `eval/routing/20261216-1134` (the holdout's 40 questions routed once with the
  shipping gazetteer, `gemini-3.5-flash-lite`; 40/40, 0 errors). Two no-retrieval questions are
  left out of the lists; the rule's population is the 36 passage questions.
- Base: [20261216-1140_m7a_holdout_base](../20261216-1140_m7a_holdout_base) on `elden_ring`.
- New: [20261216-1141_m7a_holdout_new](../20261216-1141_m7a_holdout_new) (pools on the final
  collection) and this run (the decision model over those pools; 38 pools, 0 missing answers).
- Test gate: [20261203-1652_baseline](../20261203-1652_baseline) (M5a) against
  [20261216-1143_m7a_test_dm](../20261216-1143_m7a_test_dm) (pools from
  [20261216-1143_m7a_test_new](../20261216-1143_m7a_test_new); 46 pools, 0 missing), saved
  routing `20261203-1603`.

## Labels

- Holdout: `eval/qrels/holdout1.jsonl`, 2,048 grader labels (base pairs on production's texts,
  new pairs on the final corpus's texts). judged@8 is 1.0 on every arm scored.
- Recheck: 204 labels (10%) re-graded into `eval/qrels/holdout1_recheck.jsonl`. Exact agreement
  0.725, kappa 0.740 (production's texts 0.783 / 0.796, the final corpus's 0.663 / 0.672; about
  100 labels each). Past rechecks: `v2` 0.785, `v2_m4` 0.707, `v2_m7a_dm` 0.800.
- Test gate: 191 new `test` pairs appended to `eval/qrels/v2_m7a.jsonl`; final labels and
  audits as v6 lists them.
- The maintainer's blind audit: `eval/qrels/holdout1_audit.jsonl`, 100 of the 467 pairs in
  exactly one run's top 8 (245 promoted, 222 demoted), drawn with seed 20261216, stratified by
  the grader's grade. All 100 answered, 0 skips, before any holdout score.

## v6

Brackets: paired 95% bootstrap CI, 10,000 resamples, seed 20261216.

| Labels | Population | Recall@8 | nDCG@8 | judged@8 | Verdict |
| --- | --- | --- | --- | --- | --- |
| Audited (primary) | holdout rule, 36 q | 0.262 → 0.441, +0.179 [+0.111, +0.249] | 0.564 → 0.769, +0.206 [+0.139, +0.271] | 1.0 / 1.0 | pass |
| | test gate, 42 q | 0.212 → 0.419, +0.207 [+0.153, +0.261] | 0.454 → 0.744, +0.290 [+0.222, +0.358] | 1.0 / 1.0 | pass |
| | | | | | **v6: pass** |
| Grader only (sensitivity) | holdout rule | 0.237 → 0.438, +0.201 [+0.140, +0.264] | 0.532 → 0.747, +0.215 [+0.152, +0.275] | 1.0 / 1.0 | pass |
| | test gate | 0.211 → 0.419, +0.207 [+0.153, +0.261] | 0.452 → 0.744, +0.292 [+0.223, +0.361] | 1.0 / 1.0 | pass |
| | | | | | **v6: pass** |

- The two verdicts agree.
- By nDCG@8 (audited), 30 holdout questions got better, 5 worse and 1 stayed the same. Two
  dropped by more than 0.1; the largest drop is −0.277, the largest gain +0.625.
- Power was stated in advance: the CI's half-width was expected near 0.065; it came out at
  about 0.066. The `dev` gain (+0.21) was chosen on `dev`; the holdout shows the same size.

## The maintainer's audit (reported only)

- Agreement with the grader: kappa 0.471 [0.330, 0.610] on 0/1/2, lower than the `dev`
  audit's 0.551. On "does it answer" (grade 2 or not), the two agree on 66 of 100 pairs
  (kappa 0.39).
- The disagreement is one-sided: the maintainer gave a 2 to 34 pairs the grader graded lower
  (12 from 0, 22 from 1) and never lowered a grader 2. The `dev` audit showed the same
  generosity.
- Grader bias, promoted minus demoted: +0.019 [−0.168, +0.206]. The generosity falls about
  equally on the pairs the reranker brought in and the pairs it pushed out, so the gain does
  not rest on the grader favouring the decision model's picks (the `dev` audit's bias was
  +0.268 [−0.050, +0.578]).
- nDCG@8 gain on corrected grades: +0.199 [+0.124, +0.275]. This is the verdict on the
  maintainer's grades: it holds.

## The fallback order (reported only)

When the decision model is late or over budget, serving keeps today's order on the final
collection. That order (`boost_actual` on the new pools) against production, same labels:

- Holdout: Recall@8 +0.000 [−0.053, +0.052], nDCG@8 −0.006 [−0.061, +0.054].
- `test`: Recall@8 +0.000 [−0.041, +0.038], nDCG@8 +0.020 [−0.031, +0.071].

The fallback is as good as production, no better. The file prints "v6: fail" because it comes
from the same tool; the holdout rule asks for a gain, which the fallback is not meant to give.
Its audit lines mean little: the audit was drawn for the reranked comparison, and only 65 of
its pairs fall in this one.

## Not measured here

- How often serving falls back (latency over 2 s, `RERANK_TPM` 40K): the VM check
  (gate 3, 2026-12-15) had all 60 decision calls under the limit, p95 564 ms.
- Answer quality: gate 5 (an answer-level `eval.record` with rerank on, plus a check of the
  list and count answers) comes after this.

## Next

STOP F: the maintainer decides. Nothing deploys until the full pipeline is tested end to end.
