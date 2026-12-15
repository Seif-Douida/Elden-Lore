"""Entity tags: a chunk mentioning a page under any of its names is tagged with every name of
that page (its title plus the alias names), up to 30 pages, the chunk's own page first.

Matching is case-sensitive (Qdrant's keyword match is) and runs on the chunk text only, not
the prefix. The stop-lists are the old chunker's.

M7a (Task 7, both off unless the tagger is given their inputs):
- F1: a section whose own last heading is exactly a page's name ("Other NPCs › Goldmask") is
  tagged with that page, right after the chunk's own page; headings that end sections on more
  than STRUCTURAL_HEADING_PAGES pages ("Walkthrough") and the chunker's synthetic sections
  never are.
- F2: multi-word names of things (not hubs, not mechanics) also match in any case
  ("the frenzied flame").
"""

from __future__ import annotations

from collections import defaultdict
from urllib.parse import unquote

from corpus.model import PageRecord
from corpus.parse import SECTION_SEP

MAX_ENTITY_PAGES = 30
MIN_ENTITY_LEN = 3  # drop 1-2 char "entities"

# Moved verbatim from the old chunker.
ENTITY_STOPLIST = {
    "map",
    "the",
    "and",
    "lore",
    "boss",
    "bosses",
    "npc",
    "npcs",
    "item",
    "items",
    "weapon",
    "weapons",
    "armor",
    "shield",
    "shields",
    "spell",
    "spells",
    "location",
    "locations",
    "enemy",
    "enemies",
    "guide",
    "notes",
    "note",
}
ENTITY_GLOBAL_STOP = {
    "Elden Ring",
    "World Information",
    "Equipment & Magic",
    "Equipment",
    "Items",
    "Creatures and Enemies",
    "Guides & Walkthroughs",
    "Key Items",
    "Armor",
    "Weapons",
    "NPCs",
    "Bosses",
    "Locations",
    "Skills",
    "Magic",
}
ENTITY_STAT_STOP = {
    "Str",
    "Dex",
    "Int",
    "Fai",
    "Arc",
    "Strength",
    "Dexterity",
    "Intelligence",
    "Faith",
    "Arcane",
    "Fire",
    "Light",
    "Holy",
    "Lightning",
    "Physical",
    "Magic",
    "Slash",
    "Strike",
    "Pierce",
    "Standard",
    "Combat",
    "Death",
    "HP",
    "FP",
    "Info",
    "Page",
    "Skill",
}


# F1: measured on M4c, names as last headings top out at 17 pages; Stats 1,824, Upgrade
# Materials 214, Walkthrough 207 are structural.
STRUCTURAL_HEADING_PAGES = 50
SYNTHETIC_SECTIONS = {"Overview", "Stats", "Dialogue", "Item Description"}  # chunk.py's own labels
# F2: pages under these breadcrumbs are mechanics, not things.
MECHANICS_CRUMBS = {
    "Character Information",
    "General Information",
    "Guides & Walkthroughs",
    "Damage Types",
}
CASE_STOP_TITLES = {"Sites of Grace"}  # "rest at a site of grace" is the generic term


def slug_to_name(url: str) -> str:
    """https://.../Starscourge+Radahn -> 'Starscourge Radahn' (moved verbatim)."""
    slug = url.rstrip("/").split("/")[-1]
    return unquote(slug.replace("+", " ")).strip()


def _straight(text: str) -> str:
    return text.replace("’", "'").replace("‘", "'")


def _norm(text: str) -> str:
    return " ".join(_straight(text).split())


def _usable(name: str) -> bool:
    return not (
        len(name) < MIN_ENTITY_LEN
        or name.lower() in ENTITY_STOPLIST
        or name in ENTITY_GLOBAL_STOP
        or name in ENTITY_STAT_STOP
        or name.islower()
    )


def page_names(pages: list[PageRecord]) -> dict[str, list[str]]:
    """URL -> [title, *alias names], filtered. A name claimed by two pages goes to the page
    whose title it is; otherwise it stays on both."""
    raw: dict[str, list[str]] = {}
    for page in pages:
        names: list[str] = []
        for name in [page.title, *(slug_to_name(a) for a in page.aliases)]:
            name = " ".join(_straight(name).split())
            if _usable(name) and name not in names:
                names.append(name)
        raw[page.url] = names
    claims: dict[str, list[str]] = defaultdict(list)
    for url, names in raw.items():
        for name in names:
            claims[name].append(url)
    titles = {p.url: " ".join(_straight(p.title).split()) for p in pages}
    out: dict[str, list[str]] = {}
    for url, names in raw.items():
        out[url] = [
            n
            for n in names
            if len(claims[n]) == 1 or titles[url] == n or not any(titles[u] == n for u in claims[n])
        ]
    return out


def heading_page_counts(pages: list[PageRecord]) -> dict[str, int]:
    """Last heading of a section -> number of distinct pages with a section ending in it (F1)."""
    found: dict[str, set[str]] = defaultdict(set)
    for page in pages:
        for section in page.sections:
            if section.path:
                found[_norm(section.path[-1])].add(page.url)
    return {heading: len(urls) for heading, urls in found.items()}


def case_insensitive_names(pages: list[PageRecord], names: dict[str, list[str]]) -> set[str]:
    """Names that also match in any case (F2): two words or more, on a page that is a thing,
    not a hub (its title is no page's breadcrumb), not a mechanic, not a case stop."""
    crumbs = {_norm(c) for p in pages for c in p.breadcrumb}
    out: set[str] = set()
    for page in pages:
        title = _norm(page.title)
        if title in crumbs or title in CASE_STOP_TITLES or MECHANICS_CRUMBS & set(page.breadcrumb):
            continue
        out.update(n for n in names.get(page.url, []) if len(n.split()) >= 2)
    return out


class EntityTagger:
    def __init__(
        self,
        names: dict[str, list[str]],
        breadcrumbs: dict[str, list[str]],
        subjects: dict[str, str] | None = None,
        heading_pages: dict[str, int] | None = None,
        case_names: set[str] | None = None,
    ) -> None:
        import spacy
        from spacy.matcher import PhraseMatcher

        self.names = names
        self.breadcrumbs = breadcrumbs
        self.subjects = subjects or {}
        self.heading_pages = heading_pages
        self.owners: dict[str, list[str]] = defaultdict(list)
        for url in sorted(names):
            for name in names[url]:
                self.owners[name].append(url)
        self.nlp = spacy.blank("en")
        self.matcher = PhraseMatcher(self.nlp.vocab, attr="ORTH")
        patterns = [self.nlp.make_doc(name) for name in sorted(self.owners)]
        if patterns:
            self.matcher.add("ER", patterns)
        # F2: lowercased name -> its owners, for the qualifying names only.
        self.lower_owners: dict[str, list[str]] = defaultdict(list)
        self.lower_matcher = None
        case = sorted(n for n in (case_names or set()) if n in self.owners)
        if case:
            for name in case:
                for url in self.owners[name]:
                    if url not in self.lower_owners[name.lower()]:
                        self.lower_owners[name.lower()].append(url)
            self.lower_matcher = PhraseMatcher(self.nlp.vocab, attr="LOWER")
            self.lower_matcher.add("ERL", [self.nlp.make_doc(n) for n in case])

    def _heading_pages(self, section: str) -> list[str]:
        """F1: the pages the section's own last heading names, unless it is structural."""
        if self.heading_pages is None or not section or section in SYNTHETIC_SECTIONS:
            return []
        heading = _norm(section.split(SECTION_SEP)[-1])
        if not 0 < self.heading_pages.get(heading, 0) <= STRUCTURAL_HEADING_PAGES:
            return []
        return self.owners.get(heading, [])

    def _own_names(self, page_url: str) -> list[str]:
        names = list(self.names.get(page_url, []))
        subject = _straight(self.subjects.get(page_url, ""))
        if subject and subject not in names and subject not in ENTITY_GLOBAL_STOP:
            names.insert(0, subject)
        return names

    def tag(self, raw_text: str, page_url: str, section: str = "") -> list[str]:
        doc = self.nlp.make_doc(_straight(raw_text))
        order: list[str] = [page_url]
        for url in self._heading_pages(section):
            if url not in order:
                order.append(url)
        hits = [(s, e, self.owners.get(doc[s:e].text, [])) for _m, s, e in self.matcher(doc)]
        if self.lower_matcher is not None:
            hits += [
                (s, e, self.lower_owners.get(doc[s:e].text.lower(), []))
                for _m, s, e in self.lower_matcher(doc)
            ]
        for _start, _end, urls in sorted(hits, key=lambda h: (h[0], h[0] - h[1])):
            for url in urls:
                if url not in order:
                    order.append(url)
        crumb = set(self.breadcrumbs.get(page_url, []))
        out: list[str] = []
        pages = 0
        for url in order:
            names = self._own_names(url) if url == page_url else self.names.get(url, [])
            names = [n for n in names if n not in crumb]
            if not names:
                continue
            pages += 1
            if pages > MAX_ENTITY_PAGES:
                break
            out.extend(n for n in names if n not in out)
        return out
