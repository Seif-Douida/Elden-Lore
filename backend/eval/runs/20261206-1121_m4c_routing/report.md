# Retrieval evaluation v2

Pre-registration (eval/): preregistration-v2.md `5b9bae1`, preregistration-v3.md `6352ae6`, preregistration-v4.md `b548f68`, preregistration-v5.md `8d07315`
Run: `20261206-1121_m4c_routing`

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
| H1 | `filters_actual` − `vector` | +0.031 [-0.017, +0.081] (n=83) | **fail** |
| H2 | `boost_actual` − `filters_actual` | -0.017 [-0.042, +0.007] (n=83) | **inconclusive** |
| H3 | `rerank_actual` − `boost_actual` | – | not run |

## dev passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.243 [0.210, 0.278] | 0.466 [0.422, 0.512] | 0.601 [0.534, 0.668] | 0.761 [0.682, 0.838] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.248 [0.217, 0.282] | 0.475 [0.430, 0.519] | 0.615 [0.546, 0.683] | 0.802 [0.730, 0.869] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.252 [0.219, 0.287] | 0.484 [0.435, 0.531] | 0.606 [0.536, 0.676] | 0.767 [0.689, 0.842] | 0.995 [0.989, 1.000] |
| `filters_oracle` | 0.258 [0.226, 0.292] | 0.491 [0.445, 0.538] | 0.613 [0.545, 0.683] | 0.789 [0.716, 0.860] | 0.995 [0.989, 1.000] |
| `vector` | 0.263 [0.227, 0.301] | 0.453 [0.403, 0.501] | 0.534 [0.472, 0.597] | 0.710 [0.629, 0.788] | 1.000 [1.000, 1.000] |

## test passage (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.215 [0.179, 0.253] | 0.462 [0.405, 0.516] | 0.574 [0.494, 0.658] | 0.751 [0.640, 0.857] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.220 [0.188, 0.254] | 0.476 [0.425, 0.526] | 0.599 [0.519, 0.680] | 0.779 [0.675, 0.874] | 0.994 [0.982, 1.000] |
| `filters_actual` | 0.219 [0.182, 0.259] | 0.490 [0.428, 0.554] | 0.592 [0.506, 0.679] | 0.825 [0.730, 0.917] | 0.988 [0.970, 1.000] |
| `filters_oracle` | 0.220 [0.181, 0.262] | 0.499 [0.437, 0.560] | 0.599 [0.510, 0.687] | 0.841 [0.746, 0.929] | 0.985 [0.961, 1.000] |
| `vector` | 0.230 [0.191, 0.274] | 0.484 [0.417, 0.552] | 0.580 [0.491, 0.670] | 0.730 [0.629, 0.831] | 1.000 [1.000, 1.000] |

## dev roster (mean [95% CI])

| list | recall@8 | ndcg@8 | precision@8 | mrr@8 | judged@8 |
| --- | --- | --- | --- | --- | --- |
| `boost_actual` | 0.219 [0.031, 0.469] | 0.237 [0.030, 0.459] | 0.250 [0.042, 0.486] | 0.375 [0.125, 0.750] | 1.000 [1.000, 1.000] |
| `boost_oracle` | 0.219 [0.031, 0.469] | 0.237 [0.030, 0.459] | 0.250 [0.042, 0.486] | 0.375 [0.125, 0.750] | 1.000 [1.000, 1.000] |
| `filters_actual` | 0.448 [0.271, 0.635] | 0.324 [0.161, 0.487] | 0.292 [0.125, 0.458] | 0.556 [0.300, 0.812] | 0.986 [0.958, 1.000] |
| `filters_oracle` | 0.448 [0.271, 0.635] | 0.324 [0.161, 0.487] | 0.292 [0.125, 0.458] | 0.556 [0.300, 0.812] | 0.986 [0.958, 1.000] |
| `vector` | 0.490 [0.323, 0.667] | 0.367 [0.245, 0.485] | 0.264 [0.139, 0.389] | 0.766 [0.531, 0.938] | 1.000 [1.000, 1.000] |

## Routing cost (oracle − actual, dev passage, nDCG@8; descriptive)

- filters: +0.008 [-0.005, +0.022] (n=83)
- boost: +0.009 [-0.009, +0.029] (n=83)

## Router layer (repeat 1)

n 144, errors 0, needs_retrieval_acc 1.00, intent_acc 0.94, entity_acc 0.86, group_acc 0.96

## By tag (passage, both splits, nDCG@8)

| tag | boost_actual | boost_oracle |
| --- | --- | --- |
| alias | 0.317 [0.063, 0.612] | 0.398 [0.276, 0.612] |
| ambiguous | 0.485 [0.350, 0.592] | 0.429 [0.238, 0.573] |
| bakeoff | 0.507 [0.359, 0.645] | 0.516 [0.374, 0.648] |
| context_noise | 0.407 [0.192, 0.566] | 0.408 [0.132, 0.579] |
| dlc | 0.454 [0.381, 0.524] | 0.463 [0.393, 0.532] |
| ending | 0.722 [0.664, 0.758] | 0.722 [0.664, 0.758] |
| followup | 0.507 [0.360, 0.645] | 0.471 [0.350, 0.593] |
| multi_part | 0.226 [0.109, 0.343] | 0.292 [0.109, 0.476] |
| no_intent_fit | 0.333 [0.000, 0.545] | 0.332 [0.000, 0.502] |
| superlative | 0.193 [0.193, 0.193] | 0.000 [0.000, 0.000] |
| typo | 0.445 [0.341, 0.543] | 0.465 [0.382, 0.550] |
| v1 | 0.488 [0.434, 0.539] | 0.486 [0.431, 0.538] |

## No answer in the pool (dev passage; corpus-gap signal for M4)

- no grade-2 unit (2): ambig_swords, user_radahn_level
- no grade ≥ 1 unit (1): user_radahn_level
