"""Page-level extractors, moved from the old scrape.py / common.py.

Breadcrumb, title, category, image, infobox, the stat card, dialogue, item descriptions
and walkthrough detection. Behaviour is unchanged except: `normalise` also straightens
curly apostrophes, and `extract_infobox` reads only the `div.infobox` table.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, NavigableString, Tag

from corpus.urls import BASE_URL

# ── Text normalisation ────────────────────────────────────────────────────────


def normalise(text: str) -> str:
    text = text.replace("\xa0", " ").replace("’", "'").replace("‘", "'")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ── Noise stripping ───────────────────────────────────────────────────────────

NOISE_SELECTORS: list[str] = [
    "div#wiki-commentslist",
    "div.wiki-commentslist",
    "div.comments",
    "div#comments",
    "div#wiki-content-block > div.col-sm-3",
    "nav",
    "div.wiki-nav",
    "div#header",
    "header",
    "div#footer",
    "footer",
    "div.ads",
    "div.adsbygoogle",
    "div[class*='ad-']",
    "div[class*='social']",
    "span.wiki-edit",
    "div.wiki-page-edit",
    "div.wiki-page-discussion",
    "div.wiki-rating",
    "div[class*='rating']",
    "div#wiki-content-block div.toc",
    "div#breadcrumbs-container",
]


def strip_noise(soup: BeautifulSoup) -> None:
    for sel in NOISE_SELECTORS:
        for el in soup.select(sel):
            el.decompose()
    for tag in ("script", "style", "iframe", "noscript"):
        for el in soup.find_all(tag):
            el.decompose()


# ── Diamond nav-list detection ────────────────────────────────────────────────


def is_nav_list(text: str) -> bool:
    """True if text is a ♦-separated navigation link list (not real content)."""
    if "♦" not in text or text.count("♦") < 2:
        return False
    segs = [s.strip() for s in text.split("♦") if s.strip()]
    if len(segs) < 2:
        return False
    return sum(1 for s in segs if s and s[0].isupper()) / len(segs) > 0.7


# Weapon/armor/shield/top-level CATEGORY names. The footer "related types" nav lists
# (e.g. a Whips page listing Axes · Bows · Claws · …) are the main pure-navigation
# lists that survive noise stripping — they are ≥60% category terms. Real content
# lists (a boss roster, a drop table, the 9 legendary armaments) share none of these.
_NAV_CATEGORY_TERMS = frozenset(
    {
        # weapon types
        "daggers",
        "straight swords",
        "greatswords",
        "colossal swords",
        "colossal weapons",
        "thrusting swords",
        "heavy thrusting swords",
        "light greatswords",
        "curved swords",
        "curved greatswords",
        "katanas",
        "great katanas",
        "twinblades",
        "axes",
        "greataxes",
        "hammers",
        "great hammers",
        "flails",
        "spears",
        "great spears",
        "halberds",
        "reapers",
        "whips",
        "fists",
        "claws",
        "hand-to-hand arts",
        "backhand blades",
        "beast claws",
        "perfume bottles",
        "throwing blades",
        "bows",
        "light bows",
        "greatbows",
        "crossbows",
        "ballistas",
        "glintstone staffs",
        "sacred seals",
        "torches",
        # shields
        "small shields",
        "medium shields",
        "greatshields",
        "thrusting shields",
        "shields",
        # armor slots
        "helms",
        "chest armor",
        "gauntlets",
        "leg armor",
        "helm",
        "gauntlet",
        "greaves",
        # top-level nav
        "weapons",
        "armor",
        "talismans",
        "sorceries",
        "incantations",
        "spirit ashes",
        "ashes of war",
        "skills",
        "items",
        "magic",
        "equipment",
        "spells",
        "creatures",
        "bosses",
        "npcs",
        "locations",
        "maps",
        "classes",
    }
)


def is_category_nav(items: list[str]) -> bool:
    """True if a list is a category/type navigation list (footer 'related types'),
    not real content. Requires 4+ items that are ≥60% known category terms."""
    if len(items) < 4:
        return False
    hits = sum(1 for it in items if it.strip().lower() in _NAV_CATEGORY_TERMS)
    return hits / len(items) >= 0.6


def li_own_text(li: Tag) -> str:
    """A list item's OWN text, excluding any nested <ul>/<ol> — those children are
    emitted on their own iteration, so nothing gets merged/bundled into one line."""
    parts: list[str] = []
    for child in li.children:
        name = getattr(child, "name", None)
        if name in ("ul", "ol"):
            continue
        piece = child.get_text(" ", strip=True) if name else str(child).strip()
        if piece:
            parts.append(piece)
    return clean_body_line(" ".join(parts))


# ── Image ─────────────────────────────────────────────────────────────────────


def extract_image_url(soup: BeautifulSoup) -> str | None:
    for sel in ["div.infobox img", "div#wiki-content-block img", "table.wiki_table img"]:
        for img in soup.select(sel):
            src = img.get("src", "")
            if not src:
                continue
            if any(x in src.lower() for x in ("icon", "logo", "banner", "arrow")):
                continue
            try:
                if int(img.get("width", 200)) < 80:
                    continue
            except (ValueError, TypeError):
                pass
            if src.startswith("//"):
                return "https:" + src
            if src.startswith("/"):
                return BASE_URL + src
            return src
    return None


# ── Infobox ───────────────────────────────────────────────────────────────────


def _is_mashed_stats(key: str, val: str) -> bool:
    """
    True for stat-table rows that got flattened into unreadable blobs, e.g.
        key="AttackPhy116Mag0Fire0Ligt0Holy0Crit100"  val="GuardPhy 63Mag31..."
        key="ScalingStrDDexC"                          val="RequiresStr18Dex17"
        key="Wgt.6.5"                                  val="Passive-"
    These come from weapon/boss stat grids that have no cell spacing. The same
    numbers appear cleanly in body_text, so we drop the mangled infobox copy.

    We must NOT drop short legitimate values like "FP9" (an Ash of War's FP cost)
    or "FP8 ( - 12)". The distinguishing feature of a mashed grid is *multiple*
    run-together stat groups, so we require 2+ digit-runs (or a Scaling/Requires
    CamelCase key) rather than firing on any single letter-digit token.
    """
    for s in (key, val):
        if not s:
            continue
        # 2+ separate digit-runs crammed into a (near-)spaceless token → mashed
        if len(re.findall(r"\d+", s)) >= 2 and s.count(" ") <= 1:
            return True
    # A "Scaling…"/"Requires…" key with run-together CamelCase stat codes
    if re.search(r"(Scaling|Requires)[A-Z].*[A-Z]", key) and " " not in key:
        return True
    return False


def extract_infobox(soup: BeautifulSoup) -> dict[str, str]:
    """The infobox's 2-cell rows as {label: value} (only `div.infobox`, not body tables).

    Values keep word boundaries ("480,000 Malenia's Great Rune ..."); the mashed-stats test
    still runs on the run-together text, which is what identifies a stat grid."""
    infobox: dict[str, str] = {}
    for table in soup.select("div.infobox table"):
        for row in table.find_all("tr"):
            cells = row.find_all(["td", "th"])
            if len(cells) == 2:
                tight_k = normalise(cells[0].get_text(strip=True))
                tight_v = normalise(cells[1].get_text(strip=True))
                k = " ".join(normalise(cells[0].get_text(" ", strip=True)).split())
                v = " ".join(normalise(cells[1].get_text(" ", strip=True)).split())
                if not k or not v or len(k) >= 80:
                    continue
                if is_nav_list(k) or is_nav_list(v):
                    continue
                if _is_mashed_stats(tight_k, tight_v):
                    continue  # garbled stat grid; the body has it cleanly
                infobox[k] = v
    return infobox


# ── Structured stats (weapon / spell / boss / armor stat cards) ───────────────
# Fextralife renders stat cards as: a label (text and/or an <img title>) followed
# by <div class="lineleft"> holding values as <a>Name</a> value pairs — plus plain
# <td>Label Value</td> cells (FP Cost, Slots Used, Wgt.). The generic body-text
# extractor drops the SHORT cells (2-attribute scaling, "Weak to X", "FP Cost 7")
# via its len<20 nav filter, so we parse them structurally here. First clean
# occurrence of each label wins.

_STAT_GRADES = set("SABCDE")
_STAT_ATTR = {
    "str": "str",
    "strength": "str",
    "dex": "dex",
    "dexterity": "dex",
    "int": "int",
    "intelligence": "int",
    "fai": "fai",
    "faith": "fai",
    "arc": "arc",
    "arcane": "arc",
}
_STAT_LABELS = {
    "attack": "attack",
    "guard": "guard",
    "scaling": "scaling",
    "requires": "requires",
    "weak to": "weak_to",
    "strong vs": "strong_vs",
    "resistant": "resistant",
    "immune to": "immune",
    "effect": "effect",
}


def _stat_label(div: Tag) -> str | None:
    """The stat label preceding a div.lineleft — the LAST known label keyword in the
    text before it (handles both 'Weak to<br><div>' and 'Effect…Requires<div>')."""
    parts: list[str] = []
    for node in div.parent.children:
        if node is div:
            break
        if isinstance(node, NavigableString):
            parts.append(str(node))
        elif isinstance(node, Tag) and node.name != "img":
            parts.append(node.get_text(" "))
    text = re.sub(r"\s+", " ", "".join(parts)).lower()
    best, pos = None, -1
    for lab in _STAT_LABELS:
        i = text.rfind(lab)
        if i > pos:
            pos, best = i, lab
    return best


def _lineleft_pairs(div: Tag):
    """(pairs, text): a div.lineleft yields <a>Name</a> value pairs, or plain prose
    (e.g. an Effect blurb) when it holds no anchors."""
    anchors = div.find_all("a")
    if not anchors:
        return None, div.get_text(" ", strip=True).replace("\xa0", " ").strip()
    pairs = []
    for a in anchors:
        name = a.get_text(" ", strip=True)
        val, sib = "", a.next_sibling
        while sib and not (isinstance(sib, Tag) and sib.name in ("a", "br")):
            if isinstance(sib, NavigableString):
                val += str(sib)
            sib = sib.next_sibling
        pairs.append((name, val.replace("\xa0", " ").strip()))
    return pairs, None


def extract_stats(soup: BeautifulSoup) -> dict:
    """Structured stat card → e.g.
    {"scaling": {"str":"E","dex":"D"}, "requires": {"str":16,"dex":48},
     "attack": {"phy":117}, "weak_to": ["Slash"], "weight": 7.0, "fp_cost": 7}."""
    stats: dict = {}
    for div in soup.select("table.wiki_table div.lineleft, table.infobox div.lineleft"):
        key = _STAT_LABELS.get(_stat_label(div) or "")
        if not key or key in stats:
            continue
        pairs, text = _lineleft_pairs(div)
        if key in ("scaling", "requires", "attack", "guard"):
            d: dict = {}
            for name, val in pairs or []:
                nm = _STAT_ATTR.get(name.lower(), name.lower())
                if key == "scaling":
                    if val[:1].upper() in _STAT_GRADES:
                        d[nm] = val[:1].upper()
                else:
                    m = re.search(r"-?\d+", val)
                    if m:
                        d[nm] = int(m.group())
            if d:
                stats[key] = d
        elif key in ("weak_to", "strong_vs", "resistant", "immune"):
            names = [n for n, _ in pairs] if pairs else ([text] if text else [])
            if names:
                stats[key] = names
        elif key == "effect" and (text or pairs):
            stats["effect"] = text or " ".join(n for n, _ in pairs)

    # Plain stat cells the div.lineleft parser doesn't cover.
    for td in soup.select("table.wiki_table td, table.infobox td"):
        t = td.get_text(" ", strip=True).replace("\xa0", " ")
        for pat, k, cast in (
            (r"FP Cost\s*([\d.]+)", "fp_cost", int),
            (r"Slots?\s*Used\s*(\d+)", "slots", int),
            (r"Wgt\.?\s*([\d.]+)", "weight", float),
            (r"Weight\s*([\d.]+)", "weight", float),
        ):
            m = re.match(pat, t)
            if m and k not in stats:
                try:
                    stats[k] = cast(m.group(1))
                except ValueError:
                    pass
    pieces = _set_pieces(soup)
    if len(pieces) >= 2:
        stats["pieces"] = pieces
    return stats


_PIECE_WGT = re.compile(r"Wgt\.?\s*(\d[\d .]*)")


def _set_pieces(soup: BeautifulSoup) -> list[dict]:
    """An armor set page has one table per piece: its first link names the piece and a
    'Wgt.' cell gives its weight. The set's own weight is summed from these later
    (facets.set_weights), since most set pages carry no total."""
    pieces: list[dict] = []
    for table in soup.select("table.wiki_table"):
        name = next(
            (a.get_text(strip=True) for a in table.find_all("a") if a.get_text(strip=True)), ""
        )
        for td in table.find_all("td"):
            m = _PIECE_WGT.match(td.get_text(" ", strip=True).replace("\xa0", " "))
            if m and name:
                try:
                    pieces.append(
                        {"name": name, "weight": float(m.group(1).replace(" ", "").rstrip("."))}
                    )
                except ValueError:
                    pass
                break
    return pieces


# ── Dialogue ──────────────────────────────────────────────────────────────────

_DIALOGUE_RE = re.compile(r"dialogue|speech|quotes|voice", re.I)


def extract_dialogue(soup: BeautifulSoup) -> list[str]:
    """
    Extract genuine NPC dialogue. Two reliable signals only:
      1. <blockquote> inside a table  → NPC speech blocks on Fextralife
      2. content under a 'Dialogue' / 'Speech' / 'Quotes' heading

    We deliberately do NOT scan generic <td><em> cells: on location pages
    those are italicised description captions ("A dilapidated church found
    east of Sellia...") which are NOT dialogue and were polluting the field.
    """
    lines: list[str] = []
    seen: set[str] = set()

    def _add(text: str) -> None:
        t = normalise(text)
        if len(t) >= 15 and t not in seen:
            seen.add(t)
            lines.append(t)

    # A page counts as dialogue-bearing only if it has a Dialogue/Speech heading.
    # We use that to gate the standalone-blockquote pass, so item flavour text
    # (also a blockquote) isn't mis-captured as dialogue on non-NPC pages.
    has_dialogue_section = any(
        _DIALOGUE_RE.search(h.get_text()) for h in soup.find_all(["h2", "h3", "h4"])
    )

    # 1. Blockquotes inside tables — the most reliable NPC-speech signal.
    for table in soup.find_all("table"):
        for bq in table.find_all("blockquote"):
            _add(bq.get_text(separator=" ", strip=True))

    # 1b. Standalone blockquotes (an NPC's signature line often sits outside any
    #     table) — but only on pages that actually have a dialogue section.
    if has_dialogue_section:
        content = soup.select_one("div#wiki-content-block, div.wiki-content, article") or soup
        for bq in content.find_all("blockquote"):
            if not bq.find_parent("table"):
                _add(bq.get_text(separator=" ", strip=True))

    # 2. Content under an explicit Dialogue / Speech / Quotes heading. Each
    #    container's <em>/<i> lines are MERGED into one speech (Fextralife renders
    #    a single spoken passage as many italic subtitle fragments — emitting one
    #    entry per <em> shattered multi-line dialogue). We also scan <div>, not
    #    just <p>/<ul>/<ol>, because some NPCs' lines sit in <div> wrappers.
    for heading in soup.find_all(["h2", "h3", "h4"]):
        if not _DIALOGUE_RE.search(heading.get_text()):
            continue
        sibling = heading.find_next_sibling()
        while sibling and isinstance(sibling, Tag):
            if sibling.name in ("h2", "h3", "h4"):
                break
            if sibling.name == "blockquote":
                _add(sibling.get_text(separator=" ", strip=True))
            elif sibling.name in ("p", "div", "ul", "ol"):
                ems = sibling.find_all(["em", "i"])
                if ems:
                    _add(" ".join(em.get_text(separator=" ", strip=True) for em in ems))
            sibling = sibling.find_next_sibling()

    # Fextralife renders the same speech in both a table and a blockquote, so a
    # line often appears twice — once partial, once full. Drop any entry that is a
    # substring of another (keep the longer), preserving first-seen order.
    return [t for t in lines if not any(t != other and t in other for other in lines)]


# ── Item descriptions ─────────────────────────────────────────────────────────

_DESC_RE = re.compile(r"description|lore text|flavou?r|in-game", re.I)
_DESC_MIN = 40


def extract_item_descriptions(soup: BeautifulSoup) -> list[str]:
    descs: list[str] = []
    seen: set[str] = set()

    def _add(text: str) -> None:
        t = normalise(text)
        if len(t) >= _DESC_MIN and t not in seen:
            seen.add(t)
            descs.append(t)

    for el in soup.select("div.codex, span.codex"):
        _add(el.get_text(separator=" ", strip=True))

    # The in-game flavour text sits in a div.lineleft of italic <em> paragraphs —
    # the same container class as the stat boxes, but prose with NO <a> stat
    # anchors. That distinction is what makes it separable (the old codex/heading
    # paths caught almost nothing, ~1% of item pages).
    for div in soup.select("div.lineleft"):
        if div.find(["em", "i"]) and not div.find("a"):
            _add(div.get_text(separator=" ", strip=True))

    for heading in soup.find_all(["h2", "h3", "h4"]):
        if not _DESC_RE.search(heading.get_text()):
            continue
        sibling = heading.find_next_sibling()
        collected = 0
        while sibling and isinstance(sibling, Tag) and collected < 3:
            if sibling.name == "p":
                t = sibling.get_text(separator=" ", strip=True)
                if _DESC_MIN <= len(t) <= 1000:
                    _add(t)
                    collected += 1
            elif sibling.name in ("h2", "h3", "h4"):
                break
            sibling = sibling.find_next_sibling()

    for table in soup.select("table.wiki_table"):
        headers = [th.get_text(strip=True).lower() for th in table.select("th")]
        if not any("description" in h or "effect" in h or "lore" in h for h in headers):
            continue
        for row in table.select("tr"):
            cells = row.find_all("td")
            if cells:
                longest = max(
                    (c.get_text(separator=" ", strip=True) for c in cells),
                    key=len,
                    default="",
                )
                if len(longest) >= _DESC_MIN:
                    _add(longest)

    return descs


# Inline-noise patterns to remove from body lines.
_MAP_LINK_RE = re.compile(r"\[\s*(Elden Ring\s+)?Map Link\s*\]", re.I)
_BRACKET_NOISE = re.compile(r"\[\s*\]")  # empty brackets left after removal


def clean_body_line(text: str) -> str:
    text = _MAP_LINK_RE.sub("", text)
    text = _BRACKET_NOISE.sub("", text)
    return normalise(text)


# A page is treated as a "walkthrough" (huge, section-structured, chunked
# specially) if its title says so or its body is very large.
_WALKTHROUGH_TITLE_RE = re.compile(r"walkthrough|game progress route", re.I)
_WALKTHROUGH_MIN_LEN = 50_000


def detect_doc_type(title: str, breadcrumb: list[str], body_len: int) -> str:
    crumb = " / ".join(breadcrumb).lower()
    if _WALKTHROUGH_TITLE_RE.search(title):
        return "walkthrough"
    if "walkthrough" in crumb and body_len >= _WALKTHROUGH_MIN_LEN:
        return "walkthrough"
    if body_len >= _WALKTHROUGH_MIN_LEN:
        return "walkthrough"
    return "page"


# ── Category inference ────────────────────────────────────────────────────────
# Maps breadcrumb segment keywords to a RAG category. Ordered most-specific
# to least-specific; the first match (scanning the breadcrumb from the deepest
# segment up) wins.

BREADCRUMB_CATEGORY_MAP: list[tuple[str, str]] = [
    ("Bosses", "boss"),
    ("Creatures", "boss"),
    ("Enemies", "boss"),
    ("NPCs", "quest"),
    ("Merchants", "quest"),
    ("Side Quests", "quest"),
    ("Quests", "quest"),
    ("Walkthrough", "quest"),
    ("Endings", "quest"),
    ("Crafting", "quest"),
    ("Locations", "location"),
    ("Sites of Grace", "location"),
    ("Legacy Dungeons", "location"),
    ("Lore", "lore"),
    ("Weapons", "item"),
    ("Armor", "item"),
    ("Shields", "item"),
    ("Talismans", "item"),
    ("Sorceries", "item"),
    ("Incantations", "item"),
    ("Spirit Ashes", "item"),
    ("Ashes of War", "item"),
    ("Skills", "item"),
    ("Upgrades", "item"),
    ("Key Items", "item"),
    ("Consumables", "item"),
    ("Stats", "lore"),
    ("Status Effects", "lore"),
    ("Classes", "lore"),
    ("Character", "lore"),
    ("General Information", "lore"),
]

# ── Breadcrumb + title extraction ─────────────────────────────────────────────


def extract_breadcrumb(soup: BeautifulSoup) -> list[str]:
    """
    Extract the breadcrumb trail from:
        <div id="breadcrumbs-container">
          <a href="...">World Information</a>
          <a href="...">Locations</a>
          <div id="breadcrumbs-bcontainer" style="display:none;">
            <a href="#" id="btnCreateBreadcrumb">+</a>   <!-- editor button -->
          </div>
        </div>

    Returns e.g. ["World Information", "Locations", "Caelid"].
    Returns [] when the page has no breadcrumb (top-level hub pages).
    """
    container = soup.find(id="breadcrumbs-container")
    if not container:
        return []

    # Drop the hidden editor sub-div (the '+' button)
    editor_div = container.find(id="breadcrumbs-bcontainer")
    if editor_div:
        editor_div.decompose()

    segments: list[str] = []
    for a in container.find_all("a"):
        href = a.get("href", "")
        text = a.get_text(strip=True)
        if not text or len(text) <= 1:
            continue
        if text in ("Elden Ring Wiki", ">", "/", "»", "+"):
            continue
        if href in ("#", ""):
            continue
        segments.append(text)

    return segments


def extract_title(soup: BeautifulSoup) -> str:
    """Page title, with the '| Elden Ring Wiki' suffix stripped."""
    pt = soup.find(id="page-title")
    if pt:
        return pt.get_text(strip=True).split("|")[0].strip()
    h1 = soup.find("h1")
    if h1:
        return h1.get_text(strip=True).split("|")[0].strip()
    t = soup.find("title")
    if t:
        return t.get_text(strip=True).split("|")[0].strip()
    return "Unknown"


def infer_category(breadcrumb: list[str], default: str) -> str:
    """
    Assign a RAG category from the breadcrumb.
    Scans segments from the deepest up; first keyword match wins.
    Falls back to `default` if nothing matches.
    """
    for segment in reversed(breadcrumb):
        for keyword, category in BREADCRUMB_CATEGORY_MAP:
            if keyword.lower() in segment.lower():
                return category
    return default
