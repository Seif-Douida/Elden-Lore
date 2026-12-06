# Retrieval evaluation v2

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`
Run: `20261206-1111_m4c`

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
| H1 | `filters_actual` − `vector` | +0.053 [+0.010, +0.099] (n=83) | **pass** |
| H2 | `boost_actual` − `filters_actual` | -0.013 [-0.033, +0.008] (n=83) | **inconclusive** |
| H3 | `rerank_actual` − `boost_actual` | +0.066 [+0.039, +0.094] (n=83) | **reopen** |

## dev passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.264 [0.232, 0.298] | 0.493 [0.450, 0.535] | 0.621 [0.558, 0.683] | 0.795 [0.721, 0.864] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.265 [0.235, 0.296] | 0.493 [0.451, 0.535] | 0.641 [0.576, 0.707] | 0.814 [0.745, 0.878] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.264 [0.233, 0.298] | 0.506 [0.461, 0.551] | 0.624 [0.558, 0.689] | 0.793 [0.718, 0.865] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.263 [0.232, 0.297] | 0.501 [0.458, 0.544] | 0.625 [0.560, 0.689] | 0.796 [0.722, 0.867] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.296 [0.260, 0.334] | 0.559 [0.512, 0.604] | 0.686 [0.622, 0.747] | 0.820 [0.745, 0.889] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.299 [0.263, 0.338] | 0.561 [0.517, 0.604] | 0.693 [0.631, 0.754] | 0.828 [0.756, 0.895] | 1.000 [1.000, 1.000] |
| `vector` | 0.263 [0.227, 0.301] | 0.453 [0.403, 0.501] | 0.534 [0.472, 0.597] | 0.710 [0.629, 0.788] | 1.000 [1.000, 1.000] |

## test passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.212 [0.177, 0.250] | 0.467 [0.408, 0.524] | 0.607 [0.515, 0.699] | 0.742 [0.633, 0.842] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.221 [0.189, 0.254] | 0.488 [0.438, 0.538] | 0.620 [0.536, 0.704] | 0.832 [0.737, 0.916] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.225 [0.186, 0.266] | 0.495 [0.430, 0.561] | 0.601 [0.509, 0.693] | 0.810 [0.704, 0.908] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.220 [0.182, 0.262] | 0.497 [0.434, 0.560] | 0.599 [0.507, 0.690] | 0.851 [0.756, 0.940] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.289 [0.249, 0.330] | 0.569 [0.515, 0.624] | 0.664 [0.586, 0.738] | 0.874 [0.786, 0.952] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.294 [0.256, 0.333] | 0.582 [0.533, 0.632] | 0.683 [0.611, 0.751] | 0.929 [0.857, 0.988] | 1.000 [1.000, 1.000] |
| `vector` | 0.230 [0.191, 0.274] | 0.484 [0.417, 0.552] | 0.580 [0.491, 0.670] | 0.730 [0.629, 0.831] | 1.000 [1.000, 1.000] |

## dev roster (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.219 [0.031, 0.469] | 0.275 [0.090, 0.482] | 0.292 [0.083, 0.514] | 0.292 [0.042, 0.625] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.219 [0.031, 0.469] | 0.275 [0.090, 0.482] | 0.292 [0.083, 0.514] | 0.292 [0.042, 0.625] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.385 [0.188, 0.604] | 0.296 [0.143, 0.463] | 0.278 [0.125, 0.444] | 0.438 [0.146, 0.771] | 1.000 [1.000, 1.000] |
| `filters_oracle` | 0.385 [0.188, 0.604] | 0.296 [0.143, 0.463] | 0.278 [0.125, 0.444] | 0.438 [0.146, 0.771] | 1.000 [1.000, 1.000] |
| `rerank_actual` | 0.406 [0.208, 0.615] | 0.446 [0.225, 0.673] | 0.375 [0.111, 0.667] | 0.750 [0.375, 1.000] | 1.000 [1.000, 1.000] |
| `rerank_oracle` | 0.406 [0.208, 0.615] | 0.446 [0.225, 0.673] | 0.375 [0.111, 0.667] | 0.750 [0.375, 1.000] | 1.000 [1.000, 1.000] |
| `vector` | 0.490 [0.323, 0.667] | 0.367 [0.245, 0.485] | 0.264 [0.139, 0.389] | 0.766 [0.531, 0.938] | 1.000 [1.000, 1.000] |

## Routing cost (oracle − actual, dev passage, nDCG@8; descriptive)

- filters: -0.005 [-0.031, +0.020] (n=83)
- boost: +0.001 [-0.024, +0.026] (n=83)
- rerank: +0.002 [-0.023, +0.027] (n=83)

## Router layer (repeat 1)

n 144, errors 0, needs_retrieval_acc 1.00, intent_acc 0.93, entity_acc 0.88, group_acc 0.96

## By tag (passage, both splits, nDCG@8)

| tag | boost_actual | boost_oracle |
| --- | --- | --- |
| alias | 0.322 [0.080, 0.612] | 0.520 [0.276, 0.674] |
| ambiguous | 0.541 [0.374, 0.705] | 0.461 [0.256, 0.643] |
| bakeoff | 0.503 [0.350, 0.644] | 0.520 [0.377, 0.652] |
| context_noise | 0.417 [0.202, 0.586] | 0.418 [0.142, 0.586] |
| dlc | 0.485 [0.424, 0.546] | 0.480 [0.413, 0.545] |
| ending | 0.573 [0.327, 0.745] | 0.686 [0.648, 0.745] |
| followup | 0.520 [0.406, 0.625] | 0.493 [0.399, 0.574] |
| multi_part | 0.283 [0.109, 0.458] | 0.305 [0.109, 0.501] |
| no_intent_fit | 0.322 [0.000, 0.583] | 0.351 [0.125, 0.502] |
| superlative | 0.193 [0.193, 0.193] | 0.000 [0.000, 0.000] |
| typo | 0.463 [0.353, 0.562] | 0.491 [0.409, 0.570] |
| v1 | 0.488 [0.439, 0.534] | 0.486 [0.435, 0.536] |

## No answer in the pool (dev passage; corpus-gap signal for M4)

- no grade-2 unit (2): ambig_swords, user_radahn_level
- no grade ≥ 1 unit (1): user_radahn_level
