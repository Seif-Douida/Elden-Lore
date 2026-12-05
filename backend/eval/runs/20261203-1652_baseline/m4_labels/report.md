# Retrieval evaluation v2

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`
Run: `20261203-1652_baseline`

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
| H1 | `filters_actual` − `vector` | +0.069 [+0.023, +0.117] (n=83) | **pass** |
| H2 | `boost_actual` − `filters_actual` | -0.007 [-0.028, +0.015] (n=83) | **inconclusive** |
| H3 | `rerank_actual` − `boost_actual` | +0.056 [+0.025, +0.089] (n=83) | **reopen** |

## dev passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.274 [0.235, 0.314] | 0.482 [0.438, 0.525] | 0.606 [0.543, 0.667] | 0.776 [0.700, 0.849] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.270 [0.231, 0.312] | 0.480 [0.436, 0.523] | 0.634 [0.570, 0.698] | 0.826 [0.754, 0.892] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.278 [0.241, 0.318] | 0.489 [0.441, 0.535] | 0.604 [0.540, 0.667] | 0.789 [0.710, 0.863] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.270 [0.232, 0.312] | 0.478 [0.431, 0.524] | 0.625 [0.557, 0.690] | 0.803 [0.729, 0.874] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.312 [0.273, 0.352] | 0.538 [0.492, 0.583] | 0.662 [0.601, 0.722] | 0.787 [0.713, 0.856] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.301 [0.265, 0.340] | 0.525 [0.481, 0.567] | 0.675 [0.614, 0.734] | 0.827 [0.758, 0.891] | 1.000 [1.000, 1.000] |
| `vector` | 0.250 [0.213, 0.288] | 0.420 [0.367, 0.472] | 0.530 [0.463, 0.595] | 0.622 [0.535, 0.709] | 1.000 [1.000, 1.000] |

## test passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.239 [0.192, 0.294] | 0.464 [0.406, 0.521] | 0.619 [0.530, 0.705] | 0.749 [0.634, 0.857] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.251 [0.210, 0.301] | 0.513 [0.463, 0.562] | 0.702 [0.619, 0.782] | 0.841 [0.746, 0.925] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.257 [0.207, 0.315] | 0.480 [0.423, 0.538] | 0.610 [0.524, 0.696] | 0.784 [0.672, 0.889] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.266 [0.220, 0.319] | 0.530 [0.477, 0.583] | 0.686 [0.606, 0.767] | 0.887 [0.801, 0.964] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.279 [0.225, 0.338] | 0.524 [0.458, 0.591] | 0.640 [0.554, 0.726] | 0.791 [0.675, 0.899] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.295 [0.249, 0.348] | 0.563 [0.507, 0.617] | 0.702 [0.625, 0.776] | 0.853 [0.762, 0.929] | 1.000 [1.000, 1.000] |
| `vector` | 0.235 [0.197, 0.276] | 0.466 [0.404, 0.529] | 0.548 [0.464, 0.634] | 0.727 [0.616, 0.837] | 1.000 [1.000, 1.000] |

## dev roster (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.031 [0.000, 0.094] | 0.379 [0.191, 0.564] | 0.444 [0.208, 0.681] | 0.125 [0.000, 0.375] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.031 [0.000, 0.094] | 0.379 [0.191, 0.564] | 0.444 [0.208, 0.681] | 0.125 [0.000, 0.375] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.146 [0.042, 0.292] | 0.415 [0.263, 0.560] | 0.472 [0.250, 0.708] | 0.188 [0.062, 0.375] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.146 [0.042, 0.292] | 0.415 [0.263, 0.560] | 0.472 [0.250, 0.708] | 0.188 [0.062, 0.375] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.146 [0.042, 0.292] | 0.384 [0.215, 0.538] | 0.403 [0.167, 0.653] | 0.312 [0.062, 0.625] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.146 [0.042, 0.292] | 0.384 [0.215, 0.538] | 0.403 [0.167, 0.653] | 0.312 [0.062, 0.625] | 1.000 [1.000, 1.000] |
| `vector` | 0.271 [0.062, 0.458] | 0.480 [0.370, 0.577] | 0.444 [0.278, 0.625] | 0.500 [0.125, 0.875] | 1.000 [1.000, 1.000] |

## Routing cost (oracle − actual, dev passage, nDCG@8; descriptive)

- filters: -0.010 [-0.038, +0.016] (n=83)
- boost: -0.002 [-0.029, +0.024] (n=83)
- rerank: -0.013 [-0.046, +0.016] (n=83)

## Router layer (repeat 1)

n 144, errors 0, needs_retrieval_acc 1.00, intent_acc 0.93, entity_acc 0.88, group_acc 0.96

## By tag (passage, both splits, nDCG@8)

| tag | boost_actual | boost_oracle |
| --- | --- | --- |
| alias | 0.455 [0.276, 0.781] | 0.502 [0.276, 0.781] |
| ambiguous | 0.523 [0.299, 0.727] | 0.405 [0.187, 0.614] |
| bakeoff | 0.481 [0.363, 0.601] | 0.538 [0.400, 0.664] |
| context_noise | 0.369 [0.116, 0.541] | 0.392 [0.132, 0.552] |
| dlc | 0.459 [0.376, 0.540] | 0.448 [0.369, 0.525] |
| ending | 0.544 [0.488, 0.622] | 0.514 [0.488, 0.533] |
| followup | 0.510 [0.373, 0.643] | 0.472 [0.344, 0.593] |
| multi_part | 0.269 [0.160, 0.378] | 0.246 [0.160, 0.333] |
| no_intent_fit | 0.554 [0.248, 0.848] | 0.559 [0.248, 0.805] |
| superlative | 0.413 [0.413, 0.413] | 0.000 [0.000, 0.000] |
| typo | 0.466 [0.385, 0.546] | 0.473 [0.404, 0.543] |
| v1 | 0.486 [0.438, 0.532] | 0.478 [0.426, 0.527] |

## No answer in the pool (dev passage; corpus-gap signal for M4)

- no grade-2 unit (2): ambig_swords, user_radahn_level
- no grade ≥ 1 unit (1): user_radahn_level
