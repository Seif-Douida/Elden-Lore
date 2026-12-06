# M4c corpus under v5: findings

The M4c corpus (build `m4c_20261205`, collection `elden_ring_m4c_20261205`, 41,876 chunks) was
compared with the corpus in production (`elden_ring`, 39,473 chunks) under
[preregistration-v5.md](../../preregistration-v5.md). M4c is M4's corpus with two fixes: the
wiki's front page is back, and the section boost matches only the last heading of a path.
**v5 passes on both label sets.** The maintainer decided not to switch now (see "After the
run").
The generated reports are [report.md](report.md) (this run) and
[change/change.md](change/change.md) (v5).

## v5

The saved routing `20261203-1603` (repeat 1) and the production arm `boost_actual`. Brackets:
paired 95% bootstrap CI, 10,000 resamples, seed 20261203.

| Labels | Population | Recall@8 | nDCG@8 | judged@8 | Verdict |
| --- | --- | --- | --- | --- | --- |
| Audited (primary) | rule C, `dev` | 0.266 → 0.267, +0.001 [−0.035, +0.039] | 0.481 → 0.493, +0.012 [−0.022, +0.046] | 1.0 / 1.0 | pass |
| | test gate, `test` | 0.237 → 0.213, −0.024 [−0.090, +0.025] | 0.463 → 0.467, +0.004 [−0.048, +0.055] | 1.0 / 1.0 | pass |
| | | | | | **v5: pass** |
| Grader only (sensitivity) | rule C, `dev` | −0.002 [−0.037, +0.036] | +0.008 [−0.025, +0.042] | 1.0 / 1.0 | pass |
| | test gate, `test` | −0.022 [−0.087, +0.028] | +0.007 [−0.046, +0.059] | 1.0 / 1.0 | pass |
| | | | | | **v5: pass** |

- **Rule C:** all four checks pass on both label sets. Neither metric is significantly worse,
  no point estimate drops by more than 0.02, nDCG@8 is above the baseline's, and both runs are
  fully judged. The gain is not significant: M4c matches production on `dev`; it does not beat
  it.
- **Test gate:** both checks pass on both label sets. On `test`, Recall@8 is 0.024 lower as a
  point estimate. That is more than rule C's 0.02 margin on `dev`, but the gate has no margin
  (v5: with 42 questions it only guards against a fix that helps `dev` alone), and the CI
  includes 0.
- The two verdicts agree.

Slices against production (nDCG@8, audited, reported only): drops −0.139 [−0.243, −0.052]
(n 5), quest +0.136 [+0.083, +0.186] (n 7), lore +0.061 (n 21), dialogue +0.030 (n 5), summary
+0.027 (n 6), location −0.004 (n 27), strategy −0.033 (n 10), no gold intent −0.224 [−0.265,
−0.182] (n 2), DLC +0.037 [−0.064, +0.142] (n 18). Apart from drops, only the two questions
without a gold intent have a CI entirely below 0.

## The same baseline on three label sets

| `boost_actual`, dev passage | Recall@8 | nDCG@8 |
| --- | --- | --- |
| M5a as published (labels `v2` + audit 2) | 0.528 | 0.575 |
| M5a lists on M4's grown labels ([m4_labels](../20261203-1652_baseline/m4_labels/report.md)) | 0.274 | 0.482 |
| M5a lists on M4c's grown labels ([m4c_labels](../20261203-1652_baseline/m4c_labels/report.md)) | 0.266 | 0.481 |

Each corpus added to the label set adds its own graded sections, so the shared Recall
denominator grows (M4's findings). Published numbers stay as published.

## Also reported (no rule)

- **M4c against M4** ([change_vs_m4](change_vs_m4/change.md), same labels): the two fixes
  together. That file comes from the same tool as v5's, so it prints "Rule C" and "v5" verdict
  lines. Against M4 they mean nothing: v5's baseline is the M5a lists, and this comparison is
  descriptive only.
  - `dev`: Recall@8 +0.017 [+0.004, +0.035], nDCG@8 +0.004 [−0.008, +0.016]. By nDCG@8, 15
    questions got better, 11 worse and 57 stayed the same.
  - `test`: Recall@8 +0.003 [−0.008, +0.017], nDCG@8 −0.010 [−0.032, +0.007].
  - The largest gain is "How many main DLC bosses are there?" (Recall@8 +0.5), whose grade-2
    section is on the front page.
- **The boost fix did not touch the drops loss.** It changed the boosted top 8 of 56 of the
  139 questions, against 8 for the unboosted `filters` arm, which only the front page changes.
  Yet the drops slice is identical to M4's (+0.000 on its 5 questions; of the 8 questions with
  the drops intent across all splits, only 1 has a different top 8), and the quest gain stays
  (+0.005 against M4). M4's
  diagnosis named the boost as a plausible cause of both. That did not hold: the drops loss
  and the quest gain come from elsewhere in the rebuilt corpus. Not investigated further.
- **H1 to H3 on the M4c corpus**, as input for the reranker decision:
  - H1 +0.053 [+0.010, +0.099], pass;
  - H2 −0.013 [−0.033, +0.008], inconclusive (M4: −0.018);
  - H3 +0.066 [+0.039, +0.094], reopen (M5a: +0.067; M4: +0.072).
  - The baseline re-score on the same labels gives H1 +0.069, H2 −0.007 and H3 +0.056. The
    F1 caveat in M4's findings applies unchanged: the baseline's `vector` and `filters` lists
    predate the F1 fix.
- **Grader:**
  - 97 new pairs graded into `qrels/v2_m4c.jsonl` (grades 0/1/2: 67/19/11), with the same
    grader and settings as `v2.jsonl`, on `GOOGLE_API_KEY`. 18 are front-page sections.
  - Self-consistency on the seeded 10% (`v2_m4c_recheck.jsonl`, 10 labels): exact agreement
    0.80, quadratic kappa 0.00. The kappa is degenerate: the re-grade gave all ten a 0, and a
    rater with no variance scores 0 whatever the agreement. Too few labels to say more.
  - Rule G's line on audit 2 is unchanged at 0.71; the M4 spot audit stays at 0.76.
- **Fresh routing** ([`routing/20261205-1411`](../../routing/20261205-1411/), lists
  [20261206-1121_m4c_routing](../20261206-1121_m4c_routing/report.md)):
  - Recorded in M4 with the gazetteer rebuilt from M4's corpus. The M4c gazetteer (sha256
    `ae628e8dfec10eafd89c3af0708794b572d5c8e322f1c8091f3a9a33d95af0ed`, not committed)
    differs from it only by the front page: two names added ("Elden Ring Wiki", "Elden Ring
    wiki"), and 76 counts raised by their mentions on that page.
  - Six of its top-8 `boost_actual` sections had no label yet. They were graded with the same
    grader into `qrels/v2_m4c_routing.jsonl`, which is not part of v5's labels.
  - That run's H1 line in its report.md ("fail") is information only: the routing of record is
    the saved one.
  - `boost_actual` on M4c, fresh routing minus routing of record, both scored on the same
    labels (v5's plus the two routing files). The record run's re-score on those labels is
    [routing_labels/](routing_labels/report.md). [analysis/fresh_routing.py](analysis/fresh_routing.py)
    pairs the two runs' per-question values (output in `analysis/fresh_routing.txt`):
    - `dev`: nDCG@8 −0.027 [−0.055, −0.001], Recall@8 −0.022 [−0.042, −0.004];
    - `test`: nDCG@8 −0.005 [−0.039, +0.026], Recall@8 +0.003 [−0.021, +0.025].
  - On M4 the same comparison gave nDCG@8 −0.020 [−0.049, +0.006] and Recall@8 −0.009
    [−0.023, +0.004]. On M4c both `dev` CIs lie below 0.
  - What this means for a switch: v5 holds the routing fixed at the saved decisions, recorded
    with production's gazetteer. A switched production would route with a gazetteer rebuilt
    from M4c, and the fresh routing is the closest record of that. It was recorded two days
    after the routing of record, and each was recorded once, so the router's own run-to-run
    variation and the gazetteer change cannot be told apart here.

## After the run

Nothing was adjusted or re-run. Per v5, the maintainer decides whether production switches.

**Decision (maintainer, 2026-12-06): no switch now.** M4c matches production but does not beat
it. The next milestone builds a new search on the M4c corpus. It will use several candidate
sources (filtered and unfiltered vectors, the wiki's link graph around the routed entity), merge
them and rank them with a cross-encoder. That milestone has its own pre-registration and a fresh
holdout set written by the maintainer before any tuning. Production stays on `elden_ring` and
switches once, corpus and search together, if that comparison passes.

What led there, read from this run's lists after the verdict (descriptive, no rule). On `dev`
passage questions, `boost_actual` scores nDCG@8 0.493, and `filters_actual` (no boost) 0.506.
The pinned cross-encoder over `filters` at depth 40 (`rerank_actual`) scores 0.559. Two
ceilings bound what better ranking could reach:

- the best order of `boost_actual`'s own top 20: 0.735;
- the best order of the four arms' top 20s together: 0.847.

Both are optimistic, because labels exist only for pooled sections. Of the grade-2 sections that
any arm ranks in its top 20, half sit outside `boost_actual`'s top 8, and 29% are absent from its
top 20. On drops, `boost_actual` scores 0.276 against 0.681 for the best order of its own top 20,
so that loss is in the ordering. Where the router resolved an entity, 86% of the grade-2 sections
missing from `boost_actual`'s top 20 lie on the entity's page or one wiki link from it. So do 93%
of those it ranks in its top 8: relevant sections cluster around the entity, so the link graph
can widen the search, but it can't order the results (one hop reaches a median of 78 pages).
Removing the front page from the graph leaves the 86% unchanged.

The scripts and their outputs are in [analysis/](analysis/): `headroom.py` (nDCG@8, the
ceilings, the per-intent table) and `graph_reach.py` (link distance; it needs the local build
`m4c_20261205`, which is not committed).

## Notes on the record

- `preregistration-v5.md` says it was written at 20:43 UTC. It quotes the gazetteer's sha256,
  and that file was written at 20:44:08 UTC, so the drafting ran until a few minutes later. What
  v5 relies on still holds: it was committed (`8d07315`, 2026-12-06 11:09:09 UTC) before the
  first list on the M4c collection started (11:11:10 UTC).
