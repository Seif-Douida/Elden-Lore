# Pre-registration: retrieval evaluation v2, revision 5 (the M4c corpus)

Written 2026-12-05 at 20:43 UTC, before any list, label or score on the M4c corpus existed. It
is committed on its own, before the first scored step. This file adds only what is listed
below; everything else in `preregistration-v2.md`, `preregistration-v3.md` and
`preregistration-v4.md` stands. `eval/score.py` and `eval/change.py` refuse to run while any of
the four files is uncommitted or modified, and every report names the commit of each.

## What changes

M4's corpus failed rule C under revision 4 (`eval/runs/20261205-1428_m4/findings.md`). Its
diagnosis found two causes in our code. This revision fixes both and changes nothing else.

1. **The wiki's front page is back.** Its canonical URL, `/Elden+Ring+Wiki`, was on the
   crawler's deny-list, so the M4 build left it out. It is now a page, with `/Elden+Ring` as
   its alias. The rebuild:
   - build `m4c_20261205`: 4,295 pages, 41,876 chunks (`chunks.jsonl` sha256
     `d45d50b630dc0f01d68a80048152ca2861f13a862e92607ec242b60008f2d193`);
   - against M4's build `m4_20261204b`: 49 chunks added, all on the front page, and none
     removed. One existing chunk changes, in its entity tags only: the Walkthrough overview,
     whose text names the "Elden Ring Wiki", gains that name;
   - the 49 new texts are embedded with the same model and revision (`BAAI/bge-base-en-v1.5` at
     `a5beb1e`); every other vector comes from the embedding cache, keyed by text;
   - loaded as the collection `elden_ring_m4c_20261205`, beside `elden_ring` (production,
     39,473 chunks) and `elden_ring_m4_20261204b`.
2. **The section boost reads the last heading.** M4 stores a section's heading path ("Boss
   Guide › Fight Strategy"), and the boost matched intent words anywhere in it, parent headings
   included. It now matches the last heading only. None of production's 39,473 headings
   contains "›", so on `elden_ring` the retriever's lists are unchanged.

The router, prompts, arms, depth (20) and v4's F1 fix stay as they are.

## Rule C, as in v4

Unchanged:

- **Population:** `dev` passage questions, the saved actual routing
  (`eval/routing/20261203-1603/`, repeat 1), the production arm `boost_actual`.
- **Baseline:** the M5a lists, `eval/runs/20261203-1652_baseline/`. **New:** lists on
  `elden_ring_m4c_20261205` with the same saved routing, arms and depth.
- **Checks:** not significantly worse (the paired 95% CI of new − baseline is not entirely
  below 0, for Recall@8 and nDCG@8); no point estimate drops by more than 0.02; the target slice
  (all `dev` passage questions) improves in nDCG@8; judged@8 ≥ 0.95 in both runs. 10,000
  bootstrap resamples of questions, seed 20261203.
- **Pass** = all four.

`eval/change.py` refuses to compare two runs whose routing, depth or question set differ.

## The test gate (new)

- **Population:** `test` passage questions (42), with the same routing, arm, baseline lists and
  labels as rule C.
- **Passes** when neither metric is significantly worse (for Recall@8 and nDCG@8, the paired
  95% CI of new − baseline is not entirely below 0, with the same resampling) and judged@8 ≥ 0.95
  in both runs.
- It has no point-estimate margin and no slice check. With 42 questions it only guards against
  a fix that helps `dev` alone.

**v5 passes when rule C and the test gate both pass** (`eval/change.py --test-gate`).

## Labels: the set grows once more

1. Both runs are scored against the same labels, as in v4.
2. Units in the new run's lists that carry no label are graded into a new file,
   `eval/qrels/v2_m4c.jsonl`. The grader is unchanged (`gemini-3.5-flash-lite`, thinking `low`,
   temperature 0), and so are the rubric v1, the prompt, the batching and the text cap. Only the
   API key changes: grading runs on `GOOGLE_API_KEY`. The key is named here, never stored.
3. Grading continues until judged@8 ≥ 0.95 in both runs, on `dev` and on `test`. A seeded 10%
   of the new labels is re-graded into `eval/qrels/v2_m4c_recheck.jsonl`, and the grader's
   self-consistency on it is reported.
4. Final labels: `v2.jsonl`, `v2_m4.jsonl`, then `v2_m4c.jsonl`. The maintainer's grades then
   replace the grader's, first from the second audit (`v2_audit2.jsonl`), then from M4's spot
   audit (`v2_m4_audit.jsonl`). The first audit stays a record, as in v3. No existing labels
   file is modified.
5. No spot audit in this revision.
6. The baseline is re-scored on this grown set. The numbers already published for M5a and M4
   stay as published.

## Primary verdict and a sensitivity check

- **Primary:** v5 (rule C and the test gate) on the final labels above.
- **Sensitivity check:** the same verdict on the grader's labels alone, without any audit grade.
- If the two verdicts differ, the findings go to the maintainer, who decides. Neither is
  reported as the result until then.

## Disclosed forking paths

- Both fixes were chosen after reading v4's `dev` results and its `test` numbers (Recall@8
  −0.028, nDCG@8 +0.014). So the `test` split is not a fresh holdout. The gate only guards
  against a fix that helps `dev` alone.
- Restoring the front page alone is worth about +0.012 in `dev` Recall@8 (descriptive, M4's
  diagnosis: the only grade-2 section for "How many main DLC bosses are there?" is on that
  page). M4 missed rule C's 0.02 margin by 0.0035.
- Rule C's shared Recall denominator caps reachable recall near 0.5: each corpus has about 5
  grade-2 sections per question, and only 0.79 of them are the same section in both. Rule C is
  kept as in v4 (maintainer's decision).

## Also reported (no rule)

- H1, H2 and H3 on the M4c corpus, with v2's definitions, as input for the maintainer's
  reranker decision.
- nDCG@8 per gold intent and on the DLC slice, with paired CIs, as in v4.
- M4c against the M4 run (`eval/runs/20261205-1428_m4/`) on the same labels: the effect of the
  two fixes together, descriptive only.
- The fresh routing `eval/routing/20261205-1411/` (recorded in M4 with the gazetteer rebuilt
  from M4's corpus; not recorded again): the `boost` arm's metrics on M4c. The saved routing
  stays the routing of record. Known before the run: the M4c gazetteer (sha256
  `ae628e8dfec10eafd89c3af0708794b572d5c8e322f1c8091f3a9a33d95af0ed`, not committed) differs
  from M4's only by the front page. It adds the names "Elden Ring Wiki" and "Elden Ring wiki",
  and 76 other names' counts rise by their mentions on that page.

## After the run

No adjusting and re-running without the maintainer.

- If v5 passes, the maintainer decides whether production switches. On a go, the rollout
  follows: a new snapshot, `deploy/corpus.json`, the gazetteer and the live alias.
- If v5 fails, or the two verdicts differ, the findings go to the maintainer, who decides.
  Production stays on `elden_ring` until then.
