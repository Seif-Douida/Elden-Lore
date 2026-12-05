# Rule C: `20261205-1428_m4` against `20261203-1652_baseline`

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`
Labels: grader-only (sensitivity check)
Population: dev passage questions, saved actual routing, arm `boost_actual`.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 82 | 0.276 | 0.250 | -0.026 [-0.070, +0.019] |
| ndcg@8 | 83 | 0.484 | 0.489 | +0.005 [-0.028, +0.039] |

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
| dlc | 18 | 0.467 | 0.488 | +0.021 [-0.078, +0.124] |
| intent:dialogue | 5 | 0.361 | 0.392 | +0.030 [+0.000, +0.091] |
| intent:drops | 5 | 0.416 | 0.276 | -0.139 [-0.243, -0.052] |
| intent:location | 27 | 0.456 | 0.438 | -0.018 [-0.075, +0.039] |
| intent:lore | 21 | 0.576 | 0.623 | +0.047 [-0.029, +0.128] |
| intent:none | 2 | 0.693 | 0.491 | -0.202 [-0.265, -0.139] |
| intent:quest | 7 | 0.470 | 0.582 | +0.112 [+0.044, +0.173] |
| intent:strategy | 10 | 0.466 | 0.448 | -0.018 [-0.087, +0.045] |
| intent:summary | 6 | 0.428 | 0.475 | +0.047 [-0.077, +0.169] |
