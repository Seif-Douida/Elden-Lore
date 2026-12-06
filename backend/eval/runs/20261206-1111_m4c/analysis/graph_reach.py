"""How far, in wiki links, are the grade-2 sections `boost_actual` misses from the routed
entity's page? (findings.md, "After the run"). Descriptive, read after the v5 verdict; no
rule.

Seeds: the pages of the entities the saved routing (20261203-1603, repeat 1) resolved.
Links: per section, from the build's pages.jsonl (gitignored: the build must exist locally).
Each grade-2 section present in the corpus is put in one class, first match wins: on a seed
page; its own section links to a seed; its page links to a seed; a seed page links to it;
farther. Printed twice: with the wiki's front page, and without it (it is linked from about
4,100 sections, so it could shorten paths).

  cd backend
  uv run python eval/runs/20261206-1111_m4c/analysis/graph_reach.py \
      ../data_pipeline/data/builds/m4c_20261205
"""

import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[3]
sys.path.insert(0, str(BACKEND))
from eval.ir_metrics import first_ranks  # noqa: E402
from eval.score import grades_of, load_labels  # noqa: E402
from eval.sections import load_units  # noqa: E402

SEP = " › "
FRONT = "https://eldenring.wiki.fextralife.com/Elden+Ring+Wiki"
QRELS = BACKEND / "eval" / "qrels"
ROUTING = BACKEND / "eval" / "routing" / "20261203-1603" / "decisions.jsonl"
CLASSES = (
    "on the entity page",
    "section links to entity",
    "page links to entity",
    "entity page links to it",
    "farther",
)


def link_graph(build: Path, drop: str | None):
    title_url, out_links, sec_links = {}, defaultdict(set), {}
    for line in (build / "pages.jsonl").open(encoding="utf-8"):
        p = json.loads(line)
        for t in [p["title"], *p.get("aliases", [])]:
            title_url.setdefault(t.lower(), p["url"])
        for s in p["sections"]:
            links = set()
            if p["url"] != drop:
                links = {u for b in s["blocks"] for u in b.get("links") or [] if u != drop}
            out_links[p["url"]] |= links
            sec_links[(p["url"], SEP.join(s["path"]))] = links
    in_links = defaultdict(set)
    for src, dsts in out_links.items():
        for d in dsts:
            in_links[d].add(src)
    return title_url, out_links, in_links, sec_links


def classify(unit, seeds, out_links, sec_links) -> str:
    urls = {url for url, _ in unit.sections}
    if urls & seeds:
        return CLASSES[0]
    if set().union(*(sec_links.get(s, set()) for s in unit.sections)) & seeds:
        return CLASSES[1]
    if any(seeds & out_links.get(u, set()) for u in urls):
        return CLASSES[2]
    if any(u in out_links.get(s, set()) for s in seeds for u in urls):
        return CLASSES[3]
    return CLASSES[4]


def main(build: Path) -> None:
    qrels = [QRELS / f for f in ("v2.jsonl", "v2_m4.jsonl", "v2_m4c.jsonl")]
    audits = [QRELS / "v2_audit2.jsonl", QRELS / "v2_m4_audit.jsonl"]
    grades = grades_of(load_labels(qrels, audits)[2])
    questions = json.load((BACKEND / "eval" / "sets" / "v2.json").open(encoding="utf-8"))
    by_id = {q["id"]: q for q in questions["questions"]}
    decisions = {}
    for line in ROUTING.open(encoding="utf-8"):
        r = json.loads(line)
        if r["repeat"] == 1:
            decisions[r["qid"]] = r["decision"] or {}
    units, _ = load_units(build / "embeddings" / "payloads.jsonl")
    rows = [json.loads(line) for line in (HERE.parent / "lists.jsonl").open(encoding="utf-8")]
    for drop in (None, FRONT):
        title_url, out_links, in_links, sec_links = link_graph(build, drop)
        buckets: dict[str, Counter] = defaultdict(Counter)
        sizes, no_entity_q = [], 0
        for r in rows:
            if by_id[r["qid"]]["kind"] != "passage":
                continue
            names = decisions.get(r["qid"], {}).get("entity_focus") or []
            seeds = {title_url[n.lower()] for n in names if n.lower() in title_url}
            if seeds:
                sizes.append(len(set().union(*(out_links[s] | in_links[s] for s in seeds))))
            else:
                no_entity_q += 1
            boost = first_ranks(r["lists"]["boost_actual"], 20)
            for uid, grade in grades.get(r["qid"], {}).items():
                if grade != 2 or uid not in units:
                    continue
                rank = "top 8" if uid in boost[:8] else "9-20" if uid in boost else "not in top 20"
                cls = classify(units[uid], seeds, out_links, sec_links) if seeds else "no entity"
                buckets[rank][cls] += 1
        print(f"\nlink graph {'without the front page' if drop else 'as built'}")
        print(f"  passage questions without a routed entity page: {no_entity_q}")
        print(f"  one-hop neighbourhood (pages): median {statistics.median(sizes)}")
        for rank in ("top 8", "9-20", "not in top 20"):
            c = buckets[rank]
            routed = sum(v for k, v in c.items() if k != "no entity")
            near = routed - c["farther"]
            print(f"  grade-2 sections at boost_actual rank {rank}: {sum(c.values())}")
            for k in (*CLASSES, "no entity"):
                print(f"    {k:26s} {c[k]:4d}")
            print(
                f"    within one link, of those with a routed entity: {near}/{routed}"
                f" ({near / routed:.0%})"
            )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
