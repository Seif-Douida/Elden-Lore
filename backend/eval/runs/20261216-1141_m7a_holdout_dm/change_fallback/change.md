# v6: `20261216-1141_m7a_holdout_new` against `20261216-1140_m7a_holdout_base` on the holdout

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`, preregistration-v6.md `13b8088`
Labels: audited (the maintainer's audit grades replace the grader's). Bootstrap seed 20261216.

## Holdout rule (v6)

Population: holdout passage questions; arms `boost_actual` (base) and `boost_actual`.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 36 | 0.262 | 0.262 | +0.000 [-0.053, +0.052] |
| ndcg@8 | 36 | 0.564 | 0.558 | -0.006 [-0.061, +0.054] |

judged@8: base 1.000, new 1.000

| check | result |
| --- | --- |
| nDCG@8 better (paired CI lower bound > 0) | fail |
| Recall@8 not significantly worse (paired CI upper bound >= 0) | pass |
| judged@8 >= 0.95 in both runs | pass |

## Test gate (v6)

Population: `v2` test passage questions (`20261203-1652_baseline` against `20261216-1143_m7a_test_new`); arms `boost_actual` (base) and `boost_actual`.

| metric | n | base | new | new − base [95% CI] |
| --- | --- | --- | --- | --- |
| recall@8 | 42 | 0.212 | 0.212 | +0.000 [-0.041, +0.038] |
| ndcg@8 | 42 | 0.454 | 0.474 | +0.020 [-0.031, +0.071] |

judged@8: base 1.000, new 1.000

| check | result |
| --- | --- |
| not significantly worse (paired CI upper bound >= 0, Recall@8 and nDCG@8) | pass |
| judged@8 >= 0.95 in both runs | pass |

**v6: fail** (holdout rule and test gate)

## Maintainer's audit (reported only)

Audited pairs: 65 (in exactly one top 8: promoted 228, demoted 214).
- Agreement with the grader: kappa 0.547 [0.366, 0.710]
- Grader bias, promoted minus demoted: -0.230 [-0.661, +0.200]
- nDCG@8 gain on corrected grades: +0.116 [-0.034, +0.259]
