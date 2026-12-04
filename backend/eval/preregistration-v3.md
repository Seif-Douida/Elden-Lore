# Pre-registration: retrieval evaluation v2, revision 3

Written 2026-12-03 at 23:32 UTC, after the first grader audit and before the second, which ran
from 23:36 to 00:11 UTC (each answer's time is in `eval/qrels/v2_audit2.jsonl`). It was
committed after the second audit, because the maintainer ran the audit before committing;
nothing in it has changed since 23:32 except this paragraph. No scored run existed. This file
changes only what is listed below; everything else in
`preregistration-v2.md` stands. `eval/score.py` refuses to run while either file is
uncommitted or modified, and every report names the commit of both.

## Why

Rule G failed on the first audit: quadratic-weighted kappa **0.587** (95% CI 0.486 to 0.680)
between the maintainer and the grader on 200 units (`eval/qrels/v2_audit.jsonl`), against a
threshold of 0.60. Rule G then calls for a rubric v2, a regrade of every unit and a fresh audit
of 100.

The maintainer traced the disagreement to the audit, not to the rubric (maintainer's decision,
2026-12-03). During the first audit the maintainer was not clear on what a passage was: one
section of a wiki page returned by search, to be judged as a search hit for the question, not
as an answer. The maintainer had also been given a test for grade 1 against grade 0 ("would
someone writing the answer want this section open?") that is stricter than the rubric the
grader saw. Most of the disagreement sits on that boundary: of the 83 disagreements, 32 are
grader 1 / maintainer 0.

## Changes

1. **Rubric v1 and the grader's labels stay.** No regrade.
2. **A second audit of 100 units** (`eval/qrels/v2_audit2.jsonl`), sampled as before (seed
   20261203, about a third per grader grade, shown in a shuffled order) from units not shown in
   the first audit. The audit screen shows the grader's instructions word for word
   (`INSTRUCTIONS` in `eval/grade.py`), not only the rubric. The maintainer gets no other
   guidance on how to grade.
3. **Rule G is judged on the second audit,** with the same threshold (kappa ≥ 0.60, point
   estimate). If it fails, the maintainer decides how to proceed, as rule G says for a second
   failure.
4. **Final labels:** the maintainer's grade replaces the grader's on the 100 units of the second
   audit only. The first audit's answers are kept and reported as a record, not merged.

## Known weakness

Before the second audit the maintainer saw a summary of where the first audit and the grader
disagreed: counts per grade pair, the patterns, a few examples. That can pull the second audit
toward the grader, so its kappa may overstate the agreement. Reports say so.

## Deviations already made

- **Routing** (`eval/routing/20261203-1603/`): the production router code, prompts, resolver
  and Call 2, but with the tier order set to `gemini-3.5-flash-lite` only, a 20 s deadline, and
  failed calls retried after 65 s (maintainer's ruling). This replaced the first recording
  (`eval/routing/20261203-1519/`, kept as a record), which was declared void because Gemini
  was degraded and 88 of 144 questions errored. The routing manifest records these settings.
- **Grader output parsing** (`a9eee7a`): a reply shaped as a list of one-key objects is
  accepted, and a batch that fails twice is split in half and graded again. Batches stay at
  25 units or fewer and the prompt text is unchanged.
