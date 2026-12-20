# M7a gate 5: answers with the reranked search (`eval.record`, `v1`)

Gate 5 of the M7a plan: the full stack (router, search, generator) answers the 67 `v1` questions
with the search that would ship, next to a control with production's setup. No pre-registered
rule: the maintainer reads the result and decides on the rollout (Task 10).

| run | setup |
| --- | --- |
| [20261220-1243_m7a-control](../20261220-1243_m7a-control) | production: `elden_ring` (39,473), committed gazetteer, rerank off |
| this run | shipping: `elden_ring_m7a_20261215` (41,876), the build's gazetteer (sha256 `1bdd829e…`), `RERANK_ENABLED=1`, `RERANK_MODEL=dmyes`, pool 40 per source, 2 s limit, `RERANK_TPM` 40,000 |

Both on code `101dae3` plus the recorder change committed with them, back to back on
2026-12-20 (12:43 and 13:16 UTC), 30 s apart per question, the same LLM tiers. The last
recorded run (`20261202-1301_m3c`) predates M4b/M4c, so it is not the comparison. The
incantation count, which `v1` lacks, ran once per setup from `v2`
([control](../20261220-1350_m7a-control-incant), [shipping](../20261220-1350_m7a-rerank-incant)).

## Summary

| | control | shipping |
| --- | --- | --- |
| answered | 66 of 67 (one router timeout on every tier: provider load) | 67 of 67 |
| first word, p50 / p95 | 2,341 / 5,541 ms | 2,656 / 6,060 ms |
| total, p50 / p95 | 3,068 / 6,502 ms | 3,443 / 6,724 ms |
| intent / entity accuracy | 0.935 / 0.932 | 0.952 / 0.955 |
| expected page at rank 1 / in top 8 | 0.909 / 0.977 | 0.750 / 0.955 |

- **The reranker:** 65 of 67 questions had a pool; 58 were reranked (p50 517 ms, p95 728 ms,
  max 891 ms on the laptop) and 7 fell back to today's order, all for the token budget
  (`rerank fallback: quota`). 65 retrieved lists changed.
- **Budget:** a pool costs about 13K estimated tokens (holdout median; p90 about 22K). At one
  question every 30 s the 60 s window holds two or three calls, so about one question in ten
  goes over 40K. Sustained capacity is about two reranked questions a minute, not the 3.5
  that v6 estimated. A fallback serves today's order on the new collection, which matched
  production on the holdout.
- **The expected page at rank 1** (a page-level check from M3c) drops: the reranker ranks
  passages, not pages, and often puts a broader passage that also answers above the entity's
  own page (Carian Royal Family on Ranni, The Frenzied Flame on Midra, the Endings guide on
  the Age of the Stars). Eight questions moved the page from 1 to 2-4 and one from 2 to 1
  (`m3c_followup_ranni`). One lost it from the top 8 (`user_age_of_stars`); its answer is as complete as the control's.

## List and count answers

Side by side in [gate5_answers.md](gate5_answers.md). Read by Claude; for the maintainer's
check:

- **Same in both:** Great Runes 11 (complete list), katanas 10 (both wordings), curved swords
  19, greatswords 24, main DLC bosses 10 (second wording).
- **Better:** somber ancient dragon smithing stones. The control says the wiki doesn't list
  them; the shipping run gives 6 with their locations (both wordings).
- **Incantations:** 138 → 143. The new corpus's tag fix adds Beast Claw, Cure Poison,
  Dragonfire and Greyoll's Roar, and one wrong title, "Fire Giant Incantations" (a hub page).
- **To check:**
  - Legacy dungeons: the roster has 8 in both, but the shipping answer says "26 legacy
    dungeons" from a passage that counts minor ones too.
  - Main DLC bosses (first wording): the shipping run counts all 41 DLC bosses; the control
    has no answer (router timeout).
  - Talismans: 116 in both rosters; the Task 6 audit counted 154 with the DLC. Older than
    M7a; the control's answer mentions 154, the shipping answer only 116.
  - Mandatory bosses fell back to today's order (quota).

## The other 54 answers

Side by side in [gate5_other_answers.md](gate5_other_answers.md), read in full by Claude:
4 worse, 8 better, 42 about the same.

- **Worse:** the Dark Moon Greatsword build (points to a guide instead of giving a build), how
  to access Castle Ensis (stops at the bridge), the heaviest armor (names Bull-Goat Armor, then
  lists the Leyndell Knight Set first: same roster, but Bull-Goat's notes ranked first), and
  Milady (vaguer). All four follow from which passages the reranker put on top.
- **Better:** both Radahns' drops, the route to Moonveil, the DLC entry requirements, reaching
  the Isolated Divine Tower, what Melina says of the Two Fingers (the control had nothing),
  Ranni's next step and first lines, and Midra's lore.

The maintainer read the list and count answers and judged them good (2026-12-20).

## Why the four got worse (2026-12-20)

The maintainer judged the answers good enough and asked what went wrong in the four.

- **Heaviest armor: a data bug, older than M7a, in both runs.** The answer's headline in the
  shipping run (Bull-Goat) is right; the list is wrong in both runs, for two reasons:
  1. *A set's `weight` is its first piece's weight.* `extract_stats` keeps the first
     `Wgt.`/`Weight` cell on the page. 155 of the 159 set pages have no total cell, only the
     per-piece table, so the set gets its helm's weight (Bull-Goat Set 11.3 = the helm). The
     4 pages with a total cell (Leyndell Knight 28.1, Raya Lucarian Soldier 24.7, Nomadic
     Merchant's 14.2, Snow Witch 10.4) get the real total, so they outrank everything.
  2. *The roster mixes sets and single pieces.* The superlative path ranks breadcrumb
     `Armor`, which holds both; the `" Set"` title filter exists only in `enumerate_titles`
     for an "Armor Sets" group. So the list compares chest pieces (Bull-Goat Armor 26.5) with
     whole sets.
  Summing the per-piece cells, the heaviest full sets are Bull-Goat 63.0, Verdigris 61.6,
  Fire Prelate 58.8, Solitude 57.1 and Omen 55.0. Leyndell Knight's 28.1 is its true total,
  but it ranks far lower. Two sets have more than four piece cells (Guardian 5, Highland
  Warrior 6: variants), and 33 have two or three pieces, so a sum needs care.
- **Dark Moon Greatsword build: the unfiltered half of the pool plus the yes/no question.**
  The control's 8 passages were all from the sword's page (stats, moveset, notes). In the
  shipping run, the unfiltered 40 brought "Builds with ..." sections of other items
  (Stargazer Heirloom, Green Turtle Talisman, Radagon Icon) and Godfrey Icon's notes, and
  the decision model said yes to them; the sword's stats fell to 4th. The answer then
  pointed to a build guide. The router's rewrite also differed ("best build stats talismans
  equipment" vs "build guide stats and equipment").
- **Castle Ensis access: the walkthrough's later steps ranked above the approach.** The
  shipping top 8 hold "Finding A Way Inside" twice, "Opening the Closed Gate" twice and a
  second copy of the walkthrough's "Entrance" twice. "Find the Castle Ensis Checkpoint Site
  of Grace" and the page's Overview, both in the control's top 8, are gone. The page carries
  two walkthroughs under one heading, so near-duplicates fill the slots.
- **Milady: generic route pages first.** "Shadow Lands Game Progress Route" and a
  walkthrough section ranked 1 and 2; "Where to Find Milady" moved from 1 to 3 and the
  Overview dropped out. The answer keeps the place (Castle Ensis, a ladder, a chest) but
  loses the steps.

Only the armor list is a bug with a clear fix (the corpus build and the superlative path).
The other three are ranking choices by the decision model; changing its question would be
tuning after the holdout.

**Fixed the same day** (the maintainer's go, 2026-12-20): corpus build `m7a_20261220` weighs
each set by its pieces and the superlative path ranks full sets for "armor", one slot for
"helm" / "chest" / "gauntlets" / "greaves", and one weapon class for "greatsword", "katana"...
(that path had ranked every weapon). Checked end to end on the new collection: the heaviest
armor is the Bull-Goat Set at 63.0, followed by Verdigris 61.6 and Fire Prelate 58.8.
