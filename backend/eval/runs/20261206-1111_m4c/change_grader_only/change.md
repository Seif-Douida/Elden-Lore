# Rule C: `20261206-1111_m4c` against `20261203-1652_baseline`

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`
Labels: grader-only (sensitivity check)
Population: dev passage questions, saved actual routing, arm `boost_actual`.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 82 | 0.268 | 0.266 | -0.002 [-0.037, +0.036] |
| ndcg@8 | 83 | 0.484 | 0.492 | +0.008 [-0.025, +0.042] |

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
| recall@8 | 42 | 0.237 | 0.215 | -0.022 [-0.087, +0.028] |
| ndcg@8 | 42 | 0.461 | 0.468 | +0.007 [-0.046, +0.059] |

judged@8: base 1.000, new 1.000

| check | result |
| --- | --- |
| not significantly worse (paired CI upper bound >= 0, Recall@8 and nDCG@8) | pass |
| judged@8 >= 0.95 in both runs | pass |

**v5: pass** (rule C and the test gate)

## Slices (nDCG@8; reported only)

| slice | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| dlc | 18 | 0.466 | 0.493 | +0.027 [-0.073, +0.132] |
| intent:dialogue | 5 | 0.361 | 0.392 | +0.030 [+0.000, +0.091] |
| intent:drops | 5 | 0.416 | 0.276 | -0.139 [-0.243, -0.052] |
| intent:location | 27 | 0.455 | 0.444 | -0.011 [-0.069, +0.048] |
| intent:lore | 21 | 0.576 | 0.636 | +0.060 [-0.013, +0.137] |
| intent:none | 2 | 0.693 | 0.491 | -0.202 [-0.265, -0.139] |
| intent:quest | 7 | 0.470 | 0.587 | +0.117 [+0.047, +0.180] |
| intent:strategy | 10 | 0.466 | 0.433 | -0.032 [-0.110, +0.041] |
| intent:summary | 6 | 0.424 | 0.451 | +0.027 [-0.079, +0.125] |
