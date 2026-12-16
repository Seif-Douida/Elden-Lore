# v6: `20261216-1141_m7a_holdout_dm` against `20261216-1140_m7a_holdout_base` on the holdout

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`, preregistration-v6.md `13b8088`
Labels: grader-only (sensitivity check). Bootstrap seed 20261216.

## Holdout rule (v6)

Population: holdout passage questions; arms `boost_actual` (base) and `rr_fu40_dmyes_p0_actual`.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 36 | 0.237 | 0.438 | +0.201 [+0.140, +0.264] |
| ndcg@8 | 36 | 0.532 | 0.747 | +0.215 [+0.152, +0.275] |

judged@8: base 1.000, new 1.000

| check | result |
| --- | --- |
| nDCG@8 better (paired CI lower bound > 0) | pass |
| Recall@8 not significantly worse (paired CI upper bound >= 0) | pass |
| judged@8 >= 0.95 in both runs | pass |

## Test gate (v6)

Population: `v2` test passage questions (`20261203-1652_baseline` against `20261216-1143_m7a_test_dm`); arms `boost_actual` (base) and `rr_fu40_dmyes_p0_actual`.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 42 | 0.211 | 0.419 | +0.207 [+0.153, +0.261] |
| ndcg@8 | 42 | 0.452 | 0.744 | +0.292 [+0.223, +0.361] |

judged@8: base 1.000, new 1.000

| check | result |
| --- | --- |
| not significantly worse (paired CI upper bound >= 0, Recall@8 and nDCG@8) | pass |
| judged@8 >= 0.95 in both runs | pass |

**v6: pass** (holdout rule and test gate)
