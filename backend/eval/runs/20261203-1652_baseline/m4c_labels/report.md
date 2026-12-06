# Retrieval evaluation v2

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`
Run: `20261203-1652_baseline`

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
| H1 | `filters_actual` − `vector` | +0.069 [+0.023, +0.117] (n=83) | **pass** |
| H2 | `boost_actual` − `filters_actual` | -0.007 [-0.028, +0.015] (n=83) | **inconclusive** |
| H3 | `rerank_actual` − `boost_actual` | +0.056 [+0.025, +0.089] (n=83) | **reopen** |

## dev passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.266 [0.231, 0.302] | 0.481 [0.438, 0.525] | 0.606 [0.543, 0.667] | 0.776 [0.700, 0.849] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.262 [0.227, 0.300] | 0.480 [0.435, 0.523] | 0.634 [0.570, 0.698] | 0.826 [0.754, 0.892] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.271 [0.237, 0.305] | 0.489 [0.440, 0.535] | 0.604 [0.540, 0.667] | 0.789 [0.710, 0.863] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.263 [0.228, 0.300] | 0.478 [0.431, 0.524] | 0.625 [0.557, 0.690] | 0.803 [0.729, 0.874] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.304 [0.269, 0.340] | 0.538 [0.491, 0.582] | 0.662 [0.601, 0.722] | 0.787 [0.713, 0.856] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.294 [0.261, 0.328] | 0.524 [0.480, 0.566] | 0.675 [0.614, 0.734] | 0.827 [0.758, 0.891] | 1.000 [1.000, 1.000] |
| `vector` | 0.248 [0.212, 0.286] | 0.420 [0.367, 0.472] | 0.530 [0.463, 0.595] | 0.622 [0.535, 0.709] | 1.000 [1.000, 1.000] |

## test passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.237 [0.190, 0.293] | 0.463 [0.405, 0.521] | 0.619 [0.530, 0.705] | 0.749 [0.634, 0.857] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.249 [0.207, 0.299] | 0.513 [0.462, 0.561] | 0.702 [0.619, 0.782] | 0.841 [0.746, 0.925] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.256 [0.205, 0.314] | 0.480 [0.422, 0.538] | 0.610 [0.524, 0.696] | 0.784 [0.672, 0.889] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.264 [0.218, 0.317] | 0.530 [0.476, 0.583] | 0.686 [0.606, 0.767] | 0.887 [0.801, 0.964] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.277 [0.222, 0.336] | 0.524 [0.457, 0.590] | 0.640 [0.554, 0.726] | 0.791 [0.675, 0.899] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.293 [0.246, 0.345] | 0.562 [0.506, 0.616] | 0.702 [0.625, 0.776] | 0.853 [0.762, 0.929] | 1.000 [1.000, 1.000] |
| `vector` | 0.233 [0.195, 0.274] | 0.466 [0.404, 0.529] | 0.548 [0.464, 0.634] | 0.727 [0.616, 0.837] | 1.000 [1.000, 1.000] |

## dev roster (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.031 [0.000, 0.094] | 0.372 [0.188, 0.554] | 0.444 [0.208, 0.681] | 0.125 [0.000, 0.375] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.031 [0.000, 0.094] | 0.372 [0.188, 0.554] | 0.444 [0.208, 0.681] | 0.125 [0.000, 0.375] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.146 [0.042, 0.292] | 0.409 [0.260, 0.555] | 0.472 [0.250, 0.708] | 0.188 [0.062, 0.375] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.146 [0.042, 0.292] | 0.409 [0.260, 0.555] | 0.472 [0.250, 0.708] | 0.188 [0.062, 0.375] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.146 [0.042, 0.292] | 0.384 [0.215, 0.538] | 0.403 [0.167, 0.653] | 0.312 [0.062, 0.625] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.146 [0.042, 0.292] | 0.384 [0.215, 0.538] | 0.403 [0.167, 0.653] | 0.312 [0.062, 0.625] | 1.000 [1.000, 1.000] |
| `vector` | 0.271 [0.062, 0.458] | 0.474 [0.365, 0.573] | 0.444 [0.278, 0.625] | 0.500 [0.125, 0.875] | 1.000 [1.000, 1.000] |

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
| dlc | 0.458 [0.374, 0.540] | 0.447 [0.368, 0.525] |
| ending | 0.544 [0.488, 0.622] | 0.514 [0.488, 0.533] |
| followup | 0.510 [0.373, 0.643] | 0.472 [0.344, 0.593] |
| multi_part | 0.269 [0.160, 0.378] | 0.246 [0.160, 0.333] |
| no_intent_fit | 0.550 [0.236, 0.848] | 0.555 [0.236, 0.805] |
| superlative | 0.413 [0.413, 0.413] | 0.000 [0.000, 0.000] |
| typo | 0.466 [0.385, 0.546] | 0.473 [0.404, 0.543] |
| v1 | 0.485 [0.437, 0.532] | 0.477 [0.425, 0.527] |

## No answer in the pool (dev passage; corpus-gap signal for M4)

- no grade-2 unit (2): ambig_swords, user_radahn_level
- no grade ≥ 1 unit (1): user_radahn_level
