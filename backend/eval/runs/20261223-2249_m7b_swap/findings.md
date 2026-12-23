# Decision model 2 against 1 under v7: findings

`gemini-decision-2` was compared with production's reranker, `gemini-decision-1`, on the same
passages under [preregistration-v7.md](../../preregistration-v7.md). Only the model name changed.
**Quality is "level":** too close to call, with a loss over 0.02 nDCG@8 ruled out. Under v7 that
allows a switch only if decision 2 is within the time limit and faster on the VM. The VM check has
not been run, so **production keeps decision 1**. The generated report is [swap.md](swap.md).

## Runs

- 162 passage questions, each sent to both models back to back on 2026-12-23, 21:06 to 22:08 UTC:
  [dev](../20261223-2106_m7b_dev) 84, [test](../20261223-2138_m7b_test) 42,
  [holdout](../20261223-2154_m7b_holdout) 36.
- 324 answers, 0 missing passages. Each model had one 429, retried and counted.
- 80 new pairs graded (`v2_m7b.jsonl` 52, `holdout1_m7b.jsonl` 28), 0 failed batches. The 10%
  re-grade is only 8 pairs (7 identical), too few to judge the grader's consistency.
- The maintainer answered all 60 audit pairs before any score. One pair was answered twice; the
  last answer counts.

## Quality

Brackets: paired 95% bootstrap interval, 10,000 resamples, seed 20261223.

| Labels | nDCG@8 | Recall@8 | Result |
| --- | --- | --- | --- |
| Audited (primary) | 0.718 to 0.729, +0.011 [-0.002, +0.025] | 0.392 to 0.394, +0.002 [-0.011, +0.015] | level |
| Grader only | 0.712 to 0.723, +0.011 [-0.002, +0.023] | 0.394 to 0.394, 0.000 [-0.010, +0.010] | level |

- judged@8 is 1.0 for both models.
- By set, on the primary labels, decision 2 is ahead on `dev` (+0.016) and `test` (+0.021) and
  behind on the holdout (-0.012). None of the three is significant.
- Decision 1 gave exactly the scores it gave in M7a on all 162 questions, with different response
  times. It repeats itself, so the differences above come from the model change.

## Laptop latency (reported only)

| Model | Median | 95th percentile | Maximum | Over 2 s |
| --- | --- | --- | --- | --- |
| Decision 1 | 819 ms | 1501 ms | 2313 ms | 2 of 162 |
| Decision 2 | 881 ms | 1864 ms | 2606 ms | 5 of 162 |

Decision 2 was the slower one by a median of 71 ms per question [+2, +137], and faster on 67 of
162. This does not support Google's lower-latency claim for this kind of request. The VM decides.

## The audit disagrees with the grader (exploratory)

This was looked at after the result. It does not change the verdict.

| Pairs only in the top 8 of | Pairs | Grader's yes, all pairs | Maintainer's yes, 30 pairs | Weighted to all pairs |
| --- | --- | --- | --- | --- |
| Decision 2 | 255 | 33% | 23 (77%) | 77% |
| Decision 1 | 269 | 32% | 12 (40%) | 39% |

- "Weighted" corrects for the draw, which took 10 pairs from each of the grader's three grades.
- The gap appears within every grade. Yes on decision 2's side was 6, 7 and 10 of 10 for grades 0,
  1 and 2. On decision 1's side it was 2, 5 and 5 of 10.
- The gap is unlikely to be chance alone (Fisher's exact test, p = 0.008; resampling whole
  questions, +0.13 to +0.59).
- The primary score barely shows this, because 60 answers correct only 60 of the 524 pairs on which
  the models differ. The other 464 keep the grader's labels.
- It is one small sample, read after the result. It suggests that decision 2 may be better than the
  score says. It does not prove it.

## Next (the maintainer decides)

1. Keep decision 1 and stop.
2. Run the VM check as v7 defines it. On the laptop's evidence, "faster" is unlikely.
3. Test the audit gap on new pairs, with a rule committed before any of them is answered.
