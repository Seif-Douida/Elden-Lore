# Rule C: `20261205-1428_m4` against `20261203-1652_baseline`

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`
Labels: audited (the maintainer's audit grades replace the grader's)
Population: dev passage questions, saved actual routing, arm `boost_actual`.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 82 | 0.274 | 0.250 | -0.024 [-0.068, +0.022] |
| ndcg@8 | 83 | 0.482 | 0.490 | +0.008 [-0.025, +0.042] |

judged@8: base 1.000, new 1.000

| check | result |
| --- | --- |
| not significantly worse (paired CI upper bound >= 0, Recall@8 and nDCG@8) | pass |
| no point estimate drops by more than 0.02 | fail |
| the target slice improves (nDCG@8 point estimate above the baseline) | pass |
| judged@8 >= 0.95 in both runs | pass |

Significant gain (nDCG@8 paired CI entirely above 0; reported only): no

**Rule C: fail**

## Slices (nDCG@8; reported only)

| slice | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| dlc | 18 | 0.458 | 0.489 | +0.031 [-0.070, +0.133] |
| intent:dialogue | 5 | 0.361 | 0.392 | +0.030 [+0.000, +0.091] |
| intent:drops | 5 | 0.416 | 0.276 | -0.139 [-0.243, -0.052] |
| intent:location | 27 | 0.450 | 0.439 | -0.011 [-0.069, +0.047] |
| intent:lore | 21 | 0.580 | 0.623 | +0.044 [-0.030, +0.123] |
| intent:none | 2 | 0.707 | 0.483 | -0.224 [-0.265, -0.182] |
| intent:quest | 7 | 0.453 | 0.584 | +0.131 [+0.080, +0.177] |
| intent:strategy | 10 | 0.464 | 0.445 | -0.018 [-0.087, +0.044] |
| intent:summary | 6 | 0.428 | 0.475 | +0.047 [-0.077, +0.169] |
