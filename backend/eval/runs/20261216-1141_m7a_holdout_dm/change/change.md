# v6: `20261216-1141_m7a_holdout_dm` against `20261216-1140_m7a_holdout_base` on the holdout

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`, preregistration-v6.md `13b8088`
Labels: audited (the maintainer's audit grades replace the grader's). Bootstrap seed 20261216.

## Holdout rule (v6)

Population: holdout passage questions; arms `boost_actual` (base) and `rr_fu40_dmyes_p0_actual`.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 36 | 0.262 | 0.441 | +0.179 [+0.111, +0.249] |
| ndcg@8 | 36 | 0.564 | 0.769 | +0.206 [+0.139, +0.271] |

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
| recall@8 | 42 | 0.212 | 0.419 | +0.207 [+0.153, +0.261] |
| ndcg@8 | 42 | 0.454 | 0.744 | +0.290 [+0.222, +0.358] |

judged@8: base 1.000, new 1.000

| check | result |
| --- | --- |
| not significantly worse (paired CI upper bound >= 0, Recall@8 and nDCG@8) | pass |
| judged@8 >= 0.95 in both runs | pass |

**v6: pass** (holdout rule and test gate)

## Maintainer's audit (reported only)

Audited pairs: 100 (in exactly one top 8: promoted 245, demoted 222).
- Agreement with the grader: kappa 0.471 [0.330, 0.610]
- Grader bias, promoted minus demoted: +0.019 [-0.168, +0.206]
- nDCG@8 gain on corrected grades: +0.199 [+0.124, +0.275]
