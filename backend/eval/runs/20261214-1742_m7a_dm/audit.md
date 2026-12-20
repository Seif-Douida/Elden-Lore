# Blind `dev` audit of the decision-model arm

100 pairs graded by the maintainer (0 skipped), drawn from 609 promoted + 450 demoted pairs (DM top 8 vs production). Read-out fixed in the design addendum before the draw.

## Agreement with the grader

- kappa 0.551 [0.399, 0.687], exact 0.580
- exact on promoted 0.640, on demoted 0.520
- confusion (rows grader 0/1/2, columns maintainer 0/1/2): [[20, 7, 7], [7, 10, 17], [1, 3, 28]]

## Same-family bias

- (grader - maintainer) on promoted minus on demoted: +0.268 [-0.050, +0.578] (positive = the grader overrates what the DM promotes)
- maintainer's mean grade, reweighted to each side's grade mix: promoted 1.33, demoted 1.03 (raw 1.24 / 1.24)

## nDCG@8 gain over production

| Arm | Grader labels | + maintainer's 100 | Corrected [95% CI] | Rule |
|---|---|---|---|---|
| rr_fu80_dmyes_p0_actual | +0.232 [+0.189, +0.279] | +0.226 | +0.136 [+0.053, +0.221] | holds |
| rr_f40_dmyes_p0_actual | +0.157 [+0.120, +0.197] | +0.153 | +0.072 [-0.008, +0.151] | does not hold |

Rule (proposed before grading): holds if the corrected CI lower bound > 0 and the point > +0.088 (best cross-encoder gain by the grader).

Cells (side|grader grade: maintainer grades): promoted|0: {0: 12, 1: 2, 2: 3}; promoted|1: {0: 4, 1: 4, 2: 9}; promoted|2: {2: 16}; demoted|0: {0: 8, 1: 5, 2: 4}; demoted|1: {0: 3, 1: 6, 2: 8}; demoted|2: {0: 1, 1: 3, 2: 12}
