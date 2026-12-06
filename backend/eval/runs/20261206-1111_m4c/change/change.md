# Rule C: `20261206-1111_m4c` against `20261203-1652_baseline`

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`
Labels: audited (the maintainer's audit grades replace the grader's)
Population: dev passage questions, saved actual routing, arm `boost_actual`.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 82 | 0.266 | 0.267 | +0.001 [-0.035, +0.039] |
| ndcg@8 | 83 | 0.481 | 0.493 | +0.012 [-0.022, +0.046] |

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
| recall@8 | 42 | 0.237 | 0.213 | -0.024 [-0.090, +0.025] |
| ndcg@8 | 42 | 0.463 | 0.467 | +0.004 [-0.048, +0.055] |

judged@8: base 1.000, new 1.000

| check | result |
| --- | --- |
| not significantly worse (paired CI upper bound >= 0, Recall@8 and nDCG@8) | pass |
| judged@8 >= 0.95 in both runs | pass |

**v5: pass** (rule C and the test gate)

## Slices (nDCG@8; reported only)

| slice | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| dlc | 18 | 0.457 | 0.494 | +0.037 [-0.064, +0.142] |
| intent:dialogue | 5 | 0.361 | 0.392 | +0.030 [+0.000, +0.091] |
| intent:drops | 5 | 0.416 | 0.276 | -0.139 [-0.243, -0.052] |
| intent:location | 27 | 0.449 | 0.445 | -0.004 [-0.063, +0.056] |
| intent:lore | 21 | 0.580 | 0.641 | +0.061 [-0.011, +0.137] |
| intent:none | 2 | 0.707 | 0.483 | -0.224 [-0.265, -0.182] |
| intent:quest | 7 | 0.453 | 0.589 | +0.136 [+0.083, +0.186] |
| intent:strategy | 10 | 0.464 | 0.431 | -0.033 [-0.111, +0.041] |
| intent:summary | 6 | 0.424 | 0.451 | +0.027 [-0.079, +0.125] |
