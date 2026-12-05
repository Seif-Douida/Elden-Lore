# Retrieval evaluation v2

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`
Run: `20261205-1842_m4_routing`

## Grader (rule G)

Quadratic-weighted kappa 0.71 [0.57, 0.82] on 100 audited units → **pass** (threshold 0.60).
Raw agreement 0.73; reweighted to the pool's grade mix 0.80; per grader grade 0: 0.88, 1: 0.67, 2: 0.64.
Spot audit `v2_m4_audit.jsonl`: kappa 0.76 [0.62, 0.86] on 60 units (reported; no rule).
Self-consistency `v2_recheck.jsonl`: quadratic kappa 0.78 (exact agreement 0.77) on 395 re-graded labels.
Self-consistency `v2_m4_recheck.jsonl`: quadratic kappa 0.71 (exact agreement 0.73) on 393 re-graded labels.
Earlier round `v2_audit.jsonl`: kappa 0.59 [0.49, 0.68] on 200 units → **fail** (not used for the labels; see the pre-registration's amendments).

## Rules (dev, passage, actual routing, ndcg@8, paired 95% CI)

| rule | comparison | difference | verdict |
| --- | --- | --- | --- |
| H1 | `filters_actual` − `vector` | +0.035 [-0.012, +0.085] (n=83) | **fail** |
| H2 | `boost_actual` − `filters_actual` | -0.016 [-0.042, +0.010] (n=83) | **inconclusive** |
| H3 | `rerank_actual` − `boost_actual` | – | not run |

## dev passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.241 [0.209, 0.276] | 0.469 [0.425, 0.514] | 0.598 [0.533, 0.665] | 0.766 [0.685, 0.843] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.245 [0.215, 0.279] | 0.474 [0.430, 0.517] | 0.612 [0.545, 0.680] | 0.806 [0.735, 0.874] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.253 [0.221, 0.288] | 0.485 [0.437, 0.531] | 0.607 [0.537, 0.679] | 0.767 [0.689, 0.842] | 0.995 [0.989, 1.000] |
| `filters_oracle` | 0.258 [0.227, 0.293] | 0.491 [0.444, 0.537] | 0.612 [0.542, 0.683] | 0.789 [0.716, 0.860] | 0.995 [0.989, 1.000] |
| `vector` | 0.262 [0.226, 0.301] | 0.450 [0.401, 0.498] | 0.530 [0.466, 0.594] | 0.710 [0.629, 0.788] | 1.000 [1.000, 1.000] |

## test passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.209 [0.175, 0.246] | 0.463 [0.406, 0.519] | 0.571 [0.488, 0.655] | 0.771 [0.664, 0.872] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.211 [0.181, 0.245] | 0.475 [0.423, 0.528] | 0.588 [0.506, 0.668] | 0.795 [0.692, 0.888] | 0.994 [0.982, 1.000] |
| `filters_actual` | 0.220 [0.183, 0.260] | 0.491 [0.428, 0.554] | 0.592 [0.506, 0.679] | 0.825 [0.730, 0.917] | 0.985 [0.961, 1.000] |
| `filters_oracle` | 0.222 [0.183, 0.264] | 0.499 [0.437, 0.560] | 0.599 [0.510, 0.687] | 0.841 [0.746, 0.929] | 0.985 [0.961, 1.000] |
| `vector` | 0.232 [0.194, 0.276] | 0.485 [0.418, 0.552] | 0.580 [0.491, 0.670] | 0.730 [0.629, 0.831] | 1.000 [1.000, 1.000] |

## dev roster (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.219 [0.031, 0.469] | 0.241 [0.034, 0.464] | 0.250 [0.042, 0.486] | 0.375 [0.125, 0.750] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.219 [0.031, 0.469] | 0.241 [0.034, 0.464] | 0.250 [0.042, 0.486] | 0.375 [0.125, 0.750] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.510 [0.292, 0.750] | 0.325 [0.162, 0.487] | 0.292 [0.125, 0.458] | 0.549 [0.286, 0.812] | 0.986 [0.958, 1.000] |
| `filters_oracle` | 0.510 [0.292, 0.750] | 0.325 [0.162, 0.487] | 0.292 [0.125, 0.458] | 0.549 [0.286, 0.812] | 0.986 [0.958, 1.000] |
| `vector` | 0.552 [0.354, 0.750] | 0.371 [0.251, 0.487] | 0.264 [0.139, 0.389] | 0.768 [0.536, 0.938] | 1.000 [1.000, 1.000] |

## Routing cost (oracle − actual, dev passage, nDCG@8; descriptive)

- filters: +0.006 [-0.006, +0.018] (n=83)
- boost: +0.005 [-0.014, +0.024] (n=83)

## Router layer (repeat 1)

n 144, errors 0, needs_retrieval_acc 1.00, intent_acc 0.94, entity_acc 0.86, group_acc 0.96

## By tag (passage, both splits, nDCG@8)

| tag | boost_actual | boost_oracle |
| --- | --- | --- |
| alias | 0.317 [0.063, 0.612] | 0.398 [0.276, 0.612] |
| ambiguous | 0.508 [0.418, 0.591] | 0.422 [0.236, 0.570] |
| bakeoff | 0.481 [0.346, 0.610] | 0.490 [0.361, 0.609] |
| context_noise | 0.417 [0.202, 0.586] | 0.418 [0.142, 0.586] |
| dlc | 0.458 [0.386, 0.528] | 0.465 [0.399, 0.529] |
| ending | 0.697 [0.654, 0.737] | 0.697 [0.654, 0.737] |
| followup | 0.495 [0.359, 0.624] | 0.471 [0.350, 0.593] |
| multi_part | 0.226 [0.109, 0.343] | 0.292 [0.109, 0.476] |
| no_intent_fit | 0.333 [0.000, 0.545] | 0.332 [0.000, 0.502] |
| superlative | 0.337 [0.337, 0.337] | 0.000 [0.000, 0.000] |
| typo | 0.450 [0.338, 0.561] | 0.469 [0.374, 0.568] |
| v1 | 0.487 [0.437, 0.535] | 0.481 [0.429, 0.531] |

## No answer in the pool (dev passage; corpus-gap signal for M4)

- no grade-2 unit (2): ambig_swords, user_radahn_level
- no grade ≥ 1 unit (1): user_radahn_level
