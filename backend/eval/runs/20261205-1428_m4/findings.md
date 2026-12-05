# M4 corpus under rule C: findings

The rebuilt corpus (build `m4_20261204b`, collection `elden_ring_m4_20261204b`, 41,827 chunks)
was compared with the corpus in production (`elden_ring`, 39,473 chunks) under
[preregistration-v4.md](../../preregistration-v4.md). **Rule C fails on both label sets, so
production stays on `elden_ring`** (maintainer's decision, 2026-12-05). The generated reports
are [report.md](report.md) (this run) and [change/change.md](change/change.md) (rule C).

## Rule C

`dev` passage questions, the saved routing `20261203-1603` (repeat 1), the production arm
`boost_actual`. Brackets: paired 95% bootstrap CI, 10,000 resamples, seed 20261203.

| Labels | Recall@8 | nDCG@8 | judged@8 | Verdict |
| --- | --- | --- | --- | --- |
| Audited (primary) | 0.274 → 0.250, −0.024 [−0.068, +0.022] | 0.482 → 0.490, +0.008 [−0.025, +0.042] | 1.0 / 1.0 | **fail** |
| Grader only (sensitivity) | −0.026 [−0.070, +0.019] | +0.005 [−0.028, +0.039] | 1.0 / 1.0 | **fail** |

Three checks pass: neither metric is significantly worse, the target slice improves, and both
runs are fully judged. One fails: the Recall@8 point estimate drops by more than 0.02. Unrounded,
the drop is −0.0235. The two verdicts agree.

Slices (nDCG@8, audited, reported only): drops −0.139 [−0.243, −0.052] (n 5), quest +0.131
[+0.080, +0.177] (n 7), lore +0.044 (n 21), summary +0.047 (n 6), dialogue +0.030 (n 5),
location −0.011 (n 27), strategy −0.018 (n 10), DLC +0.031 [−0.070, +0.133] (n 18).

## Three sets of numbers for the same baseline

| `boost_actual`, dev passage | Recall@8 | nDCG@8 |
| --- | --- | --- |
| M5a as published (labels `v2` + audit 2) | 0.528 | 0.575 |
| M5a lists re-scored on the grown labels ([m4_labels](../20261203-1652_baseline/m4_labels/report.md)) | 0.274 | 0.482 |
| M4 lists on the grown labels (this run) | 0.250 | 0.490 |

The grown set adds the new corpus's graded sections. Each corpus has about 5 grade-2 sections
per question, and only 0.79 of them are the same section in both. So the shared Recall
denominator roughly doubles, and neither run can reach much above 0.5. M5a's published
numbers stay as published.

## Also reported (no rule)

- **H1 to H3 on the new corpus**, as input for the reranker decision:
  - H1 +0.057 [+0.016, +0.102], pass;
  - H2 −0.018 [−0.042, +0.006], inconclusive;
  - H3 +0.072 [+0.044, +0.100], reopen (M5a: +0.067).
  - The baseline re-score gives H1 +0.069, H2 −0.007 and H3 +0.056.
  - Caveat: the baseline's `vector` and `filters` lists predate the F1 fix (fetch 40 before
    cutting to depth 20), and this run's lists have it. Its H1 and H2 therefore mix F1 with the
    corpus change. Rule C compares `boost_actual`, which F1 does not change.
- **Grader:**
  - The maintainer's spot audit of 60 sections found only in the new corpus: kappa 0.76
    [0.62, 0.86].
  - Self-consistency on a re-graded 10% of the new labels: kappa 0.71 (M5a 0.78).
  - Rule G's line on audit 2 is unchanged at 0.71. Its "reweighted" agreement now reads 0.80,
    against M5a's published 0.79, because the pool's grade mix includes the new labels. It is
    descriptive only.
- **Roster counts against today's corpus:** equal except Incantations 138 → 143 and Armor
  884 → 886.
- **The `test` split, once:**
  - Recall@8 0.239 → 0.212 (−0.028);
  - nDCG@8 0.464 → 0.477 (+0.014).
  - This is the same pattern as `dev`.
- **Fresh routing** ([`routing/20261205-1411`](../../routing/20261205-1411/), lists
  [20261205-1842_m4_routing](../20261205-1842_m4_routing/report.md)):
  - It was recorded with the gazetteer rebuilt from the new corpus (sha256
    `71502915b78d313d8b26d94f6b8957c9b099dd6dde9f8d914a3ba79fa55ef08a`). That gazetteer is not
    committed, because production keeps the old corpus.
  - 43 of 144 questions differ from the routing of record in at least one field. Entity: 36,
    mostly naming. Intent: 2. Five questions lost their entity: three because Call 1 named
    none, and two because Call 2 rejected the new shortlist.
  - `boost_actual` on the new corpus, fresh routing minus routing of record: nDCG@8 −0.020
    [−0.049, +0.006], Recall@8 −0.009 [−0.023, +0.004] (dev).
  - 42 of its top-8 sections had no label yet. They were graded with the same grader and
    rubric into `qrels/v2_m4_routing.jsonl`, which is not part of rule C's labels. That run's
    H1 line is information only: the routing of record is the saved one.

## What is behind the failure (descriptive, after the verdict; nothing re-scored)

- **The drop is concentrated.** 26 dev questions got worse, 26 better and 30 stayed the same.
  The five largest losses outweigh the whole drop.
- **The largest loss is "How many main DLC bosses are there?"** (Recall 1.00 → 0.00).
  - Its only grade-2 section was on the wiki's front page.
  - The front page's canonical URL, `/Elden+Ring+Wiki`, is on the crawler's deny-list.
  - The old crawl reached the page as `/Elden+Ring` and never checked its canonical link, so
    today's corpus has it (48 chunks). The new inventory follows canonical links and leaves
    it out.
  - The Bosses page splits its DLC boss list into one section per boss in both corpora, so
    the split is not a cause.
- **The drop is not double counting.** When near-identical sections from the two corpora count
  as one, both runs' Recall@8 rises to about 0.45, and the gap stays at −0.030.
- **The grader is not biased against the new corpus.**
  - 1,099 sections were graded in both corpora: same page, same last heading, nearly the same
    text.
  - Their grades agree exactly 78% of the time.
  - Where they differ, the new copy was graded higher 141 times and lower 97 times.
- **The boost reads heading paths.**
  - The retriever boosts a chunk when its `section_heading` contains a word tied to the
    question's intent. In the new corpus that field is a heading path ("Boss Guide › Fight
    Strategy") on 12,299 chunks, so parent headings match too.
  - Matches per intent, new corpus, with the old corpus in brackets: drops 5,686 (4,331),
    quest 1,875 (749), summary 11,552 (6,784).
  - H2 slid from −0.007 to −0.018.
  - This plausibly explains both the drops loss and the quest gain.

A follow-up is proposed: put the front page back, and have the boost match only the last
heading of a path. It would be compared under a new pre-registration, written before scoring.
