"""Entity tags: a chunk mentioning a page under any of its names is tagged with every name of
that page (its title plus the alias names), up to 30 pages, the chunk's own page first.

Matching is case-sensitive (Qdrant's keyword match is) and runs on the chunk text only, not
the prefix. The stop-lists are the old chunker's.
"""

from __future__ import annotations

from collections import defaultdict
from urllib.parse import unquote

from corpus.model import PageRecord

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


def slug_to_name(url: str) -> str:
    """https://.../Starscourge+Radahn -> 'Starscourge Radahn' (moved verbatim)."""
    slug = url.rstrip("/").split("/")[-1]
    return unquote(slug.replace("+", " ")).strip()


def _straight(text: str) -> str:
    return text.replace("’", "'").replace("‘", "'")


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


class EntityTagger:
    def __init__(
        self,
        names: dict[str, list[str]],
        breadcrumbs: dict[str, list[str]],
        subjects: dict[str, str] | None = None,
    ) -> None:
        import spacy
        from spacy.matcher import PhraseMatcher

        self.names = names
        self.breadcrumbs = breadcrumbs
        self.subjects = subjects or {}
        self.owners: dict[str, list[str]] = defaultdict(list)
        for url in sorted(names):
            for name in names[url]:
                self.owners[name].append(url)
        self.nlp = spacy.blank("en")
        self.matcher = PhraseMatcher(self.nlp.vocab, attr="ORTH")
        patterns = [self.nlp.make_doc(name) for name in sorted(self.owners)]
        if patterns:
            self.matcher.add("ER", patterns)

    def _own_names(self, page_url: str) -> list[str]:
        names = list(self.names.get(page_url, []))
        subject = _straight(self.subjects.get(page_url, ""))
        if subject and subject not in names and subject not in ENTITY_GLOBAL_STOP:
            names.insert(0, subject)
        return names

    def tag(self, raw_text: str, page_url: str) -> list[str]:
        doc = self.nlp.make_doc(_straight(raw_text))
        order: list[str] = [page_url]
        for _mid, start, end in sorted(self.matcher(doc), key=lambda m: (m[1], m[1] - m[2])):
            for url in self.owners.get(doc[start:end].text, []):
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
