# Rule C: `20261206-1111_m4c` against `20261205-1428_m4`

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`
Labels: audited (the maintainer's audit grades replace the grader's)
Population: dev passage questions, saved actual routing, arm `boost_actual`.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 82 | 0.249 | 0.267 | +0.017 [+0.004, +0.035] |
| ndcg@8 | 83 | 0.489 | 0.493 | +0.004 [-0.008, +0.016] |

judged@8: base 1.000, new 1.000

| check | result |
| --- | --- |
| not significantly worse (paired CI upper bound >= 0, Recall@8 and nDCG@8) | pass |
| no point estimate drops by more than 0.02 | pass |
| the target slice improves (nDCG@8 point estimate above the baseline) | pass |
| judged@8 >= 0.95 in both runs | pass |

Significant gain (nDCG@8 paired CI entirely above 0; reported only): no

**Rule C: pass**

## Test gate (v5)

Population: test passage questions, same routing and arm.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 42 | 0.210 | 0.213 | +0.003 [-0.008, +0.017] |
| ndcg@8 | 42 | 0.477 | 0.467 | -0.010 [-0.032, +0.007] |

judged@8: base 1.000, new 1.000

| check | result |
| --- | --- |
| not significantly worse (paired CI upper bound >= 0, Recall@8 and nDCG@8) | pass |
| judged@8 >= 0.95 in both runs | pass |

**v5: pass** (rule C and the test gate)

## Slices (nDCG@8; reported only)

| slice | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| dlc | 18 | 0.487 | 0.494 | +0.007 [-0.014, +0.028] |
| intent:dialogue | 5 | 0.392 | 0.392 | +0.000 [+0.000, +0.000] |
| intent:drops | 5 | 0.276 | 0.276 | +0.000 [+0.000, +0.000] |
| intent:location | 27 | 0.438 | 0.445 | +0.007 [-0.000, +0.015] |
| intent:lore | 21 | 0.623 | 0.641 | +0.018 [-0.020, +0.056] |
| intent:none | 2 | 0.483 | 0.483 | +0.000 [+0.000, +0.000] |
| intent:quest | 7 | 0.584 | 0.589 | +0.005 [-0.006, +0.020] |
| intent:strategy | 10 | 0.445 | 0.431 | -0.014 [-0.043, +0.000] |
| intent:summary | 6 | 0.468 | 0.451 | -0.017 [-0.086, +0.034] |
