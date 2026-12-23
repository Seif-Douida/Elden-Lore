# v7: gemini-decision-2 against gemini-decision-1 on the same pools

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`, preregistration-v6.md `13b8088`, preregistration-v7.md `9f6834c`
Runs: dev `20261223-2106_m7b_dev`, test `20261223-2138_m7b_test`, holdout `20261223-2154_m7b_holdout`. Seed 20261223.

## Primary: the maintainer's answers applied

| metric | n | decision 1 | decision 2 | difference [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 160 | 0.392 | 0.394 | +0.002 [-0.011, +0.015] |
| ndcg@8 | 161 | 0.718 | 0.729 | +0.011 [-0.002, +0.025] |
| recall@8, dev only | 82 | 0.362 | 0.365 | +0.003 [-0.014, +0.023] |
| ndcg@8, dev only | 83 | 0.683 | 0.699 | +0.016 [-0.003, +0.036] |
| recall@8, test only | 42 | 0.412 | 0.428 | +0.016 [-0.001, +0.036] |
| ndcg@8, test only | 42 | 0.741 | 0.762 | +0.021 [-0.002, +0.047] |
| recall@8, holdout only | 36 | 0.438 | 0.419 | -0.019 [-0.051, +0.013] |
| ndcg@8, holdout only | 36 | 0.771 | 0.759 | -0.012 [-0.041, +0.018] |

nDCG@8 per question: decision 2 higher on 79, lower on 63, equal on 19. judged@8: 1.000 and 1.000.

- gain: no
- loss_ruled_out: yes
- recall_not_worse: yes
- judged: yes

**Quality: level** (too close to call, a loss over 0.02 ruled out: switch only if also faster on the VM)

## Sensitivity check: the grader's labels alone

| metric | n | decision 1 | decision 2 | difference [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 160 | 0.394 | 0.394 | -0.000 [-0.010, +0.010] |
| ndcg@8 | 161 | 0.712 | 0.723 | +0.011 [-0.002, +0.023] |
| recall@8, dev only | 82 | 0.365 | 0.358 | -0.007 [-0.019, +0.005] |
| ndcg@8, dev only | 83 | 0.681 | 0.689 | +0.007 [-0.010, +0.025] |
| recall@8, test only | 42 | 0.415 | 0.421 | +0.007 [-0.011, +0.025] |
| ndcg@8, test only | 42 | 0.743 | 0.760 | +0.016 [-0.009, +0.044] |
| recall@8, holdout only | 36 | 0.435 | 0.442 | +0.007 [-0.020, +0.032] |
| ndcg@8, holdout only | 36 | 0.747 | 0.758 | +0.012 [-0.014, +0.038] |

nDCG@8 per question: decision 2 higher on 77, lower on 62, equal on 22. judged@8: 1.000 and 1.000.

- gain: no
- loss_ruled_out: yes
- recall_not_worse: yes
- judged: yes

**Quality: level** (too close to call, a loss over 0.02 ruled out: switch only if also faster on the VM)

## The yes/no audit (reported)

- Pairs only in decision 2's top 8: 30 answered, yes on 23 (the grader: 10), agreement on 17
- Pairs only in decision 1's top 8: 30 answered, yes on 12 (the grader: 10), agreement on 18

## Decision 1 today against its M7a run (reported)

| metric | n | then | today | difference [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 160 | 0.392 | 0.392 | +0.000 [+0.000, +0.000] |
| ndcg@8 | 161 | 0.718 | 0.718 | +0.000 [+0.000, +0.000] |

## Laptop latency, 162 questions (reported)

| model | p50 | p95 | max | failed tries |
| --- | --- | --- | --- | --- |
| gemini-decision-1 | 819 ms | 1501 ms | 2313 ms | {'429': 1} |
| gemini-decision-2 | 881 ms | 1864 ms | 2606 ms | {'429': 1} |

Median per-question difference (2 - 1): +71 ms [+2, +137]
