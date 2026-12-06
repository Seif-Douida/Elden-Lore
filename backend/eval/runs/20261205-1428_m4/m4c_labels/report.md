# Retrieval evaluation v2

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`
Run: `20261205-1428_m4`

## Grader (rule G)

Quadratic-weighted kappa 0.71 [0.57, 0.82] on 100 audited units → **pass** (threshold 0.60).
Raw agreement 0.73; reweighted to the pool's grade mix 0.80; per grader grade 0: 0.88, 1: 0.67, 2: 0.64.
Spot audit `v2_m4_audit.jsonl`: kappa 0.76 [0.62, 0.86] on 60 units (reported; no rule).
Self-consistency `v2_recheck.jsonl`: quadratic kappa 0.78 (exact agreement 0.77) on 395 re-graded labels.
Self-consistency `v2_m4_recheck.jsonl`: quadratic kappa 0.71 (exact agreement 0.73) on 393 re-graded labels.
Self-consistency `v2_m4c_recheck.jsonl`: quadratic kappa 0.00 (exact agreement 0.80) on 10 re-graded labels.
Earlier round `v2_audit.jsonl`: kappa 0.59 [0.49, 0.68] on 200 units → **fail** (not used for the labels; see the pre-registration's amendments).

## Rules (dev, passage, actual routing, ndcg@8, paired 95% CI)

| rule | comparison | difference | verdict |
| --- | --- | --- | --- |
| H1 | `filters_actual` − `vector` | +0.057 [+0.016, +0.102] (n=83) | **pass** |
| H2 | `boost_actual` − `filters_actual` | -0.018 [-0.042, +0.006] (n=83) | **inconclusive** |
| H3 | `rerank_actual` − `boost_actual` | +0.072 [+0.044, +0.100] (n=83) | **reopen** |

## dev passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.249 [0.218, 0.283] | 0.489 [0.447, 0.530] | 0.612 [0.548, 0.674] | 0.799 [0.724, 0.869] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.253 [0.224, 0.286] | 0.485 [0.442, 0.528] | 0.629 [0.564, 0.695] | 0.815 [0.745, 0.881] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.267 [0.236, 0.301] | 0.507 [0.462, 0.551] | 0.625 [0.560, 0.689] | 0.793 [0.718, 0.865] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.264 [0.233, 0.298] | 0.500 [0.457, 0.543] | 0.624 [0.558, 0.688] | 0.796 [0.722, 0.867] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.299 [0.262, 0.337] | 0.561 [0.514, 0.606] | 0.689 [0.625, 0.750] | 0.820 [0.745, 0.889] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.301 [0.264, 0.339] | 0.561 [0.516, 0.604] | 0.693 [0.631, 0.754] | 0.828 [0.756, 0.895] | 1.000 [1.000, 1.000] |
| `vector` | 0.263 [0.226, 0.301] | 0.450 [0.400, 0.498] | 0.530 [0.466, 0.594] | 0.710 [0.629, 0.788] | 1.000 [1.000, 1.000] |

## test passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.210 [0.176, 0.246] | 0.477 [0.420, 0.535] | 0.613 [0.524, 0.699] | 0.777 [0.674, 0.873] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.214 [0.184, 0.247] | 0.488 [0.438, 0.539] | 0.611 [0.529, 0.693] | 0.842 [0.747, 0.925] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.228 [0.190, 0.268] | 0.502 [0.440, 0.565] | 0.610 [0.521, 0.699] | 0.813 [0.711, 0.909] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.224 [0.186, 0.264] | 0.504 [0.443, 0.564] | 0.608 [0.519, 0.696] | 0.853 [0.761, 0.940] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.286 [0.247, 0.325] | 0.571 [0.516, 0.626] | 0.667 [0.592, 0.741] | 0.870 [0.779, 0.948] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.291 [0.254, 0.328] | 0.584 [0.534, 0.633] | 0.686 [0.614, 0.754] | 0.925 [0.857, 0.984] | 1.000 [1.000, 1.000] |
| `vector` | 0.231 [0.192, 0.274] | 0.484 [0.417, 0.552] | 0.580 [0.491, 0.670] | 0.730 [0.629, 0.831] | 1.000 [1.000, 1.000] |

## dev roster (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.219 [0.031, 0.469] | 0.281 [0.092, 0.493] | 0.278 [0.083, 0.500] | 0.375 [0.125, 0.750] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.219 [0.031, 0.469] | 0.281 [0.092, 0.493] | 0.278 [0.083, 0.500] | 0.375 [0.125, 0.750] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.385 [0.188, 0.604] | 0.295 [0.141, 0.462] | 0.278 [0.125, 0.444] | 0.432 [0.146, 0.771] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.385 [0.188, 0.604] | 0.295 [0.141, 0.462] | 0.278 [0.125, 0.444] | 0.432 [0.146, 0.771] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.406 [0.208, 0.615] | 0.446 [0.225, 0.673] | 0.375 [0.111, 0.667] | 0.750 [0.375, 1.000] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.406 [0.208, 0.615] | 0.446 [0.225, 0.673] | 0.375 [0.111, 0.667] | 0.750 [0.375, 1.000] | 1.000 [1.000, 1.000] |
| `vector` | 0.490 [0.323, 0.667] | 0.368 [0.246, 0.486] | 0.264 [0.139, 0.389] | 0.768 [0.536, 0.938] | 1.000 [1.000, 1.000] |

## Routing cost (oracle − actual, dev passage, nDCG@8; descriptive)

- filters: -0.007 [-0.032, +0.017] (n=83)
- boost: -0.003 [-0.028, +0.022] (n=83)
- rerank: -0.000 [-0.024, +0.024] (n=83)

## Router layer (repeat 1)

n 144, errors 0, needs_retrieval_acc 1.00, intent_acc 0.93, entity_acc 0.88, group_acc 0.96

## By tag (passage, both splits, nDCG@8)

| tag | boost_actual | boost_oracle |
| --- | --- | --- |
| alias | 0.322 [0.080, 0.612] | 0.520 [0.276, 0.674] |
| ambiguous | 0.555 [0.423, 0.696] | 0.455 [0.244, 0.637] |
| bakeoff | 0.479 [0.338, 0.612] | 0.492 [0.363, 0.611] |
| context_noise | 0.417 [0.202, 0.586] | 0.418 [0.142, 0.586] |
| dlc | 0.481 [0.418, 0.544] | 0.469 [0.402, 0.535] |
| ending | 0.564 [0.327, 0.700] | 0.673 [0.654, 0.700] |
| followup | 0.519 [0.406, 0.624] | 0.486 [0.399, 0.563] |
| multi_part | 0.283 [0.109, 0.458] | 0.285 [0.109, 0.461] |
| no_intent_fit | 0.370 [0.145, 0.583] | 0.377 [0.204, 0.502] |
| superlative | 0.337 [0.337, 0.337] | 0.000 [0.000, 0.000] |
| typo | 0.463 [0.353, 0.562] | 0.483 [0.392, 0.567] |
| v1 | 0.484 [0.436, 0.531] | 0.476 [0.424, 0.525] |

## No answer in the pool (dev passage; corpus-gap signal for M4)

- no grade-2 unit (2): ambig_swords, user_radahn_level
- no grade ≥ 1 unit (1): user_radahn_level
