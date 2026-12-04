"""Build report: invariants (the build fails on any), counts, and the diff against today's corpus.

Chunks and pages are plain dicts here, as read back from the build's JSONL files.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path

from corpus.blocks import render_block
from corpus.copies import block_key
from corpus.model import Block
from corpus.pack import SHORT_CHARS as SHORT_PIECE_CHARS
from corpus.pack import render as render_atoms
from corpus.urls import is_wiki_page, normalise_url

MAX_POINTS = 50_000
MAX_TOKENS = 480  # without special tokens (the packer's budget)
MAX_TOKENS_SPECIAL = 512  # with [CLS]/[SEP]: the embedder's truncation length
SHORT_CHARS = SHORT_PIECE_CHARS  # chunks shorter than this must be whole sections
EXAMPLES = 5  # examples listed per failed invariant

ROSTER_GROUPS = (
    "Katanas",
    "Greatswords",
    "Curved Swords",
    "Curved Greatswords",
    "Talismans",
    "Incantations",
    "Great Runes",
    "Torches",
    "Legacy Dungeons",
    "Armor",
)


def _fail(name: str, items: Iterable, what: str) -> str:
    items = list(items)
    shown = ", ".join(str(i) for i in items[:EXAMPLES])
    more = f" (+{len(items) - EXAMPLES} more)" if len(items) > EXAMPLES else ""
    return f"{name}: {len(items)} {what}: {shown}{more}"


def _collapse(lines: Iterable[str]) -> list[str]:
    return [" ".join(line.split()) for line in lines]


def _line_run(lines: Iterable[str]) -> str:
    """Whitespace-collapsed lines joined by NUL, so `in` matches whole runs of lines only."""
    return "\x00" + "\x00".join(_collapse(lines)) + "\x00"


def _count_run(lines: list[str], run: list[str]) -> int:
    n = len(run)
    return sum(1 for i in range(len(lines) - n + 1) if lines[i : i + n] == run)


def _kept_block_lines(page: dict, homes: dict[str, str]) -> list[list[str]]:
    """The rendered lines of each of the page's kept blocks: not boilerplate, or boilerplate
    whose home is this page (`homes` maps each boilerplate key to its home URL)."""
    kept = []
    for section in page.get("sections", []):
        for row in section["blocks"]:
            block = Block.from_dict(row)
            if homes.get(block_key(block), page.get("url")) == page.get("url"):
                kept.append(_collapse(render_atoms(render_block(block, 0)).split("\n")))
    return kept


def _boilerplate_leaks(chunks: list[dict], pages: list[dict], boilerplate: list[dict]) -> list[str]:
    """Boilerplate blocks whose lines reach a non-home page's chunks more often than that page's
    kept blocks account for (a longer list holding the same lines is another block)."""
    by_url = {p["url"]: p for p in pages}
    homes = {row["key"]: row["home"] for row in boilerplate}
    lines: dict[str, list[list[str]]] = defaultdict(list)
    runs = []
    for c in chunks:
        lines[c["url"]].append(_collapse(c["raw_text"].split("\n")))
        runs.append((c["url"], _line_run(c["raw_text"].split("\n"))))
    leaked = []
    for row in boilerplate:
        needle, want = _line_run(row["lines"]), _collapse(row["lines"])
        extra = set()
        for url in {u for u, run in runs if needle in run} - {row["home"]}:
            found = sum(_count_run(chunk, want) for chunk in lines[url])
            kept = _kept_block_lines(by_url.get(url, {}), homes)
            if found > sum(_count_run(block, want) for block in kept):
                extra.add(url)
        if extra:
            leaked.append(f"{row['key'][:60]!r} on {len(extra)} pages besides its home")
    return leaked


def entity_focus_names(decisions_path: Path) -> set[str]:
    names: set[str] = set()
    for line in Path(decisions_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            focus = (json.loads(line).get("decision") or {}).get("entity_focus") or []
            names.update(focus)
    return names


def routing_vocab_missing(
    new_chunks: list[dict], old_chunks: list[dict], decisions_path: Path
) -> list[str]:
    """Entity names of the saved routing that today's chunks carry and the build's do not."""
    old = {e for c in old_chunks for e in c.get("entities") or []}
    new = {e for c in new_chunks for e in c.get("entities") or []}
    return sorted(n for n in entity_focus_names(decisions_path) if n in old and n not in new)


def invariants(
    chunks: list[dict],
    pages: list[dict],
    count_tokens: Callable[[str], int],
    count_with_special: Callable[[str], int],
    *,
    inventory_urls: Iterable[str] | None = None,
    denied_urls: Iterable[str] | None = None,
    boilerplate: list[dict] | None = None,
    old_chunks: list[dict] | None = None,
    decisions_path: Path | None = None,
    max_points: int = MAX_POINTS,
) -> list[str]:
    """Failed invariants as "name: detail" lines; empty when the build is sound."""
    failures: list[str] = []

    big = [
        c["chunk_id"]
        for c in chunks
        if count_tokens(c["text"]) > MAX_TOKENS
        or count_with_special(c["text"]) > MAX_TOKENS_SPECIAL
    ]
    if big:
        failures.append(_fail("size", big, f"chunks over {MAX_TOKENS}/{MAX_TOKENS_SPECIAL} tokens"))

    per_section = Counter((c["url"], c["section_heading"]) for c in chunks)
    short = [
        c["chunk_id"]
        for c in chunks
        if len(c["raw_text"]) < SHORT_CHARS and per_section[(c["url"], c["section_heading"])] > 1
    ]
    if short:
        failures.append(
            _fail(
                "short_chunk",
                short,
                f"chunks under {SHORT_CHARS} chars that are part of a split section",
            )
        )

    if boilerplate:
        leaked = _boilerplate_leaks(chunks, pages, boilerplate)
        if leaked:
            failures.append(
                _fail("boilerplate", leaked, "boilerplate blocks on more than one page")
            )

    # pages with no chunk at all are the coverage invariant's
    chunk_urls = {c["url"] for c in chunks}
    with_overview = {c["url"] for c in chunks if c["section_heading"] == "Overview"}
    no_overview = sorted(
        p["url"] for p in pages if p["url"] in chunk_urls and p["url"] not in with_overview
    )
    if no_overview:
        failures.append(_fail("overview", no_overview, "pages without an Overview chunk"))

    ids = Counter(c["chunk_id"] for c in chunks)
    dupes = sorted(i for i, n in ids.items() if n > 1)
    if dupes:
        failures.append(_fail("unique_ids", dupes, "duplicate chunk ids"))

    if len(chunks) > max_points:
        failures.append(f"points: {len(chunks)} chunks > {max_points}")

    expected = {p["url"] for p in pages} | set(inventory_urls or [])
    uncovered = sorted(expected - chunk_urls)
    if uncovered:
        failures.append(_fail("coverage", uncovered, "inventoried pages without chunks"))

    if old_chunks is not None:
        known = {p["url"] for p in pages} | {a for p in pages for a in p.get("aliases") or []}
        known |= set(denied_urls or [])  # dropped on purpose: the cached file is deny-listed
        lost = sorted(
            {
                u
                for u in (normalise_url(c["url"]) for c in old_chunks)
                if u not in known and is_wiki_page(u)
            }
        )
        if lost:
            failures.append(
                _fail("old_pages", lost, "pages of today's corpus missing from the build")
            )
        if decisions_path is not None:
            missing = routing_vocab_missing(chunks, old_chunks, decisions_path)
            if missing:
                failures.append(_fail("routing_vocab", missing, "saved-routing entity names lost"))
    return failures


def roster_counts(chunks: list[dict], groups: Iterable[str] = ROSTER_GROUPS) -> dict[str, int]:
    """Distinct titles of `page` chunks with the group in their breadcrumb, per group."""
    titles: dict[str, set[str]] = {g: set() for g in groups}
    for c in chunks:
        if c.get("doc_type") != "page":
            continue
        for g in titles:
            if g in (c.get("breadcrumb") or []):
                titles[g].add(c["title"])
    return {g: len(t) for g, t in titles.items()}


def intent_heading_matches(chunks: list[dict], profiles: dict) -> dict[str, int]:
    """Per intent profile, chunks whose heading contains one of its section words (the retriever's
    section-boost test)."""
    out: dict[str, int] = {}
    for intent, profile in profiles.items():
        words = profile["sections"]
        out[intent] = sum(
            1 for c in chunks if any(w in c["section_heading"].lower() for w in words)
        )
    return out


def diff(
    new_chunks: list[dict], old_chunks: list[dict], aliases: dict[str, str] | None = None
) -> dict:
    """Pages new vs old; old URLs are normalised and mapped through the build's aliases."""
    aliases = aliases or {}
    new_urls = {c["url"] for c in new_chunks}
    old_urls = {normalise_url(c["url"]) for c in old_chunks}
    old_mapped = {aliases.get(u, u) for u in old_urls}
    return {
        "pages": {"old": len(old_urls), "new": len(new_urls)},
        "chunks": {"old": len(old_chunks), "new": len(new_chunks)},
        "pages_new": sorted(new_urls - old_mapped),
        "pages_removed": sorted(u for u in old_urls if aliases.get(u, u) not in new_urls),
    }


def _percentiles(values: list[int]) -> dict[str, int]:
    if not values:
        return {}
    s = sorted(values)
    pick = {"p50": 0.50, "p90": 0.90, "p99": 0.99}
    out = {k: s[min(len(s) - 1, int(q * len(s)))] for k, q in pick.items()}
    out["max"] = s[-1]
    return out


def summarise(
    chunks: list[dict],
    pages: list[dict],
    count_tokens: Callable[[str], int],
    *,
    old_chunks: list[dict] | None,
    profiles: dict,
    boilerplate: list[dict],
    inventory_report: dict,
    parse_report: dict,
    failures: list[str],
) -> dict:
    """Everything report.md shows, as one JSON-able dict."""
    facets: dict[str, Counter] = defaultdict(Counter)
    for c in chunks:
        for k, v in (c.get("facets") or {}).items():
            if k != "subject":
                facets[k][json.dumps(v) if isinstance(v, (list, dict)) else str(v)] += 1
    aliases = {a: p["url"] for p in pages for a in p.get("aliases") or []}
    dlc_pages = sorted({c["url"] for c in chunks if (c.get("facets") or {}).get("dlc")})
    out = {
        "ok": not failures,
        "failures": failures,
        "pages": len({c["url"] for c in chunks}),
        "chunks": len(chunks),
        "sections": len({(c["url"], c["section_heading"]) for c in chunks}),
        "distinct_texts": len({c["raw_text"] for c in chunks}),
        "tokens": _percentiles([count_tokens(c["text"]) for c in chunks]),
        "chunk_types": dict(sorted(Counter(c["chunk_type"] for c in chunks).items())),
        "doc_types": dict(sorted(Counter(c["doc_type"] for c in chunks).items())),
        "dlc_pages": len(dlc_pages),
        "facets": {
            k: dict(sorted(v.items(), key=lambda kv: -kv[1])[:15])
            for k, v in sorted(facets.items())
        },
        "roster": {"new": roster_counts(chunks)},
        "intent_heading_matches": {"new": intent_heading_matches(chunks, profiles)},
        "boilerplate": [{k: r[k] for k in ("key", "home", "pages")} for r in boilerplate],
        "skipped": inventory_report.get("skipped", []),
        "conflicts": inventory_report.get("conflicts", []),
        "parse_failures": parse_report.get("failed", []),
    }
    if old_chunks is not None:
        out["diff"] = diff(chunks, old_chunks, aliases)
        out["roster"]["old"] = roster_counts(old_chunks)
        out["intent_heading_matches"]["old"] = intent_heading_matches(old_chunks, profiles)
    return out


def render(summary: dict) -> str:
    """report.md from `summarise`'s dict."""
    lines = [f"# Corpus build report — {'OK' if summary['ok'] else 'FAILED'}", ""]
    if summary["failures"]:
        lines += ["## Failed invariants", ""] + [f"- {f}" for f in summary["failures"]] + [""]
    lines += [
        "## Counts",
        "",
        f"- pages {summary['pages']}, chunks {summary['chunks']}, sections {summary['sections']}, "
        f"distinct texts {summary['distinct_texts']}, DLC pages {summary['dlc_pages']}",
        f"- tokens (with prefix): {summary['tokens']}",
        f"- chunk types: {summary['chunk_types']}",
        f"- doc types: {summary['doc_types']}",
        "",
    ]
    if "diff" in summary:
        d = summary["diff"]
        lines += [
            "## Against today's corpus",
            "",
            f"- pages old {d['pages']['old']} → new {d['pages']['new']}; chunks old "
            f"{d['chunks']['old']} → new {d['chunks']['new']}",
            f"- pages new: {len(d['pages_new'])}; pages removed: {len(d['pages_removed'])}",
            "",
        ]
        if d["pages_removed"]:
            lines += ["Removed:", ""] + [f"- {u}" for u in d["pages_removed"]] + [""]
    lines += [
        "## Rosters (distinct page titles per breadcrumb group)",
        "",
        "| group | old | new |",
        "|---|---|---|",
    ]
    old_roster = summary["roster"].get("old", {})
    for g, n in summary["roster"]["new"].items():
        lines.append(f"| {g} | {old_roster.get(g, '')} | {n} |")
    lines += [
        "",
        "## Chunks matching each intent's section words",
        "",
        "| intent | old | new |",
        "|---|---|---|",
    ]
    old_matches = summary["intent_heading_matches"].get("old", {})
    for intent, n in summary["intent_heading_matches"]["new"].items():
        lines.append(f"| {intent} | {old_matches.get(intent, '')} | {n} |")
    lines += ["", "## Facets (top values)", ""]
    lines += [f"- {k}: {v}" for k, v in summary["facets"].items()]
    lines += [
        "",
        f"## Boilerplate ({len(summary['boilerplate'])} blocks kept on their home page only)",
        "",
    ]
    lines += [
        f"- {r['pages']} pages, home {r['home']}: {r['key'][:100]!r}"
        for r in summary["boilerplate"]
    ]
    lines += ["", f"## Skipped files ({len(summary['skipped'])})", ""]
    lines += [f"- {s}" for s in summary["skipped"]]
    lines += ["", f"## Conflicting copies ({len(summary['conflicts'])}, newest kept)", ""]
    lines += [f"- {u}" for u in summary["conflicts"]]
    if summary["parse_failures"]:
        lines += ["", "## Parse failures", ""] + [f"- {f}" for f in summary["parse_failures"]]
    return "\n".join(lines) + "\n"
