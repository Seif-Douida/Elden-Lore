"""Parse a cached wiki page into a PageRecord: a section tree of typed blocks.

Walks `div#wiki-content-block` in document order after the noise rules. h2/h3/h4 form the
heading path; paragraphs, lists (with depth), tables (header rows, spans expanded, tab
labels as captions) and quotes become blocks. Page-level fields come from `extract.py`.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, NavigableString, Tag
from bs4.element import CData, Comment, Declaration, Doctype, ProcessingInstruction

from corpus.extract import (
    clean_body_line,
    detect_doc_type,
    extract_breadcrumb,
    extract_dialogue,
    extract_image_url,
    extract_infobox,
    extract_item_descriptions,
    extract_stats,
    extract_title,
    infer_category,
    is_category_nav,
    is_nav_list,
    normalise,
    strip_noise,
)
from corpus.inventory import PageEntry
from corpus.model import Block, PageRecord, Section, Table
from corpus.urls import is_wiki_page, normalise_url, to_absolute

HEADING_LEVELS = {"h2": 2, "h3": 3, "h4": 4}
SECTION_SEP = " › "
# Labels of chunks built outside the body (chunk.py). A body section with one of these labels
# is numbered like a repeat, so (url, section_heading) stays unique (the eval's unit key).
RESERVED_LABELS = frozenset({"Overview", "Stats", "Dialogue", "Item Description"})

# Removed from the content block on top of extract.NOISE_SELECTORS: the infobox (read into
# PageRecord.infobox first), tab title strips (icons only) and video embeds.
PARSE_NOISE = ["div.infobox", "div.tabtitle", "div.youtube", "div.embed-responsive"]

_INLINE = frozenset(
    "a abbr b big cite code del em font i img ins label mark q s small span strike strong "
    "sub sup time u br".split()
)
_BREAKS = frozenset(
    "p div ul ol li table tr blockquote h1 h2 h3 h4 h5 h6 details summary section article "
    "figure figcaption dl dt dd pre hr center form".split()
)
_BLOCK_CHILDREN = ["p", "div", "ul", "ol", "table", "blockquote", "h2", "h3", "h4", "details"]
_SKIP_STRINGS = (Comment, Declaration, Doctype, ProcessingInstruction, CData)
_WS = re.compile(r"\s+")
_MAX_SPAN = 50


_HEADING_STRIP = " -–—:·|,"
_AFTER_TITLE = r"(?=$|[\s\-–—:·|,.(])"  # the title ends at a separator ("Ranni's" keeps "Ranni")


def clean_heading(heading: str, title: str) -> str:
    """Strip a leading "Elden Ring <Title>" / "<Title>" / "Elden Ring"; "" when nothing is left.

    The title matches word by word, ignoring punctuation between words, so
    "Malenia, Blade of Miquella Boss Info" loses the title of "Malenia Blade of Miquella"."""
    h = heading.strip()
    words = re.findall(r"\w+", title)
    if words:
        title_re = r"\W*".join(re.escape(w) for w in words)
        m = re.match(rf"(?:elden ring\W+)?{title_re}{_AFTER_TITLE}", h, re.I)
        if m:
            return h[m.end() :].strip(_HEADING_STRIP)
    if re.match(rf"elden ring{_AFTER_TITLE}", h, re.I):
        return h[len("elden ring") :].strip(_HEADING_STRIP)
    return h


# ── text ──────────────────────────────────────────────────────────────────────


def _raw(node, skip: frozenset[str] = frozenset()) -> str:
    """Text with "\n" only at <br> and block boundaries (source newlines are spaces)."""
    parts: list[str] = []

    def rec(n) -> None:
        if isinstance(n, _SKIP_STRINGS):
            return
        if isinstance(n, NavigableString):
            parts.append(_WS.sub(" ", str(n)))
            return
        if n.name in skip or n.name == "img":
            return
        if n.name == "br":
            parts.append("\n")
            return
        brk = n.name in _BREAKS
        cell = n.name in ("td", "th")
        parts.append("\n" if brk else " " if cell else "")
        for c in n.children:
            rec(c)
        parts.append("\n" if brk else " " if cell else "")

    if isinstance(node, list):
        for n in node:
            rec(n)
    else:
        rec(node)
    return "".join(parts)


def _lines(raw: str) -> list[str]:
    return [line for line in (clean_body_line(x) for x in raw.split("\n")) if line]


def text_of(node, skip: frozenset[str] = frozenset()) -> str:
    """Block text: lines kept, whitespace and quotes normalised, map-link noise removed."""
    return "\n".join(_lines(_raw(node, skip)))


def line_of(node, skip: frozenset[str] = frozenset()) -> str:
    """One-line text (table cells, list items, headings)."""
    return " ".join(_lines(_raw(node, skip)))


def _links(nodes) -> list[str]:
    out: list[str] = []
    for node in nodes:
        if not isinstance(node, Tag):
            continue
        anchors = [node] if node.name == "a" else node.find_all("a")
        for a in anchors:
            url = to_absolute(a.get("href", ""))
            if url and is_wiki_page(url):
                url = normalise_url(url)
                if url not in out:
                    out.append(url)
    return out


# ── tables ────────────────────────────────────────────────────────────────────


def _span(cell: Tag, attr: str) -> int:
    try:
        return max(1, min(int(cell.get(attr, 1) or 1), _MAX_SPAN))
    except (TypeError, ValueError):
        return 1


def _grid(trs: list[Tag]) -> list[dict[int, tuple[str, bool, bool]]]:
    """Rows as {column: (text, is_th, is_colspan_continuation)}, spans expanded."""
    pending: dict[int, list] = {}  # column -> [rows left, cell tuple]
    grid = []
    for tr in trs:
        row: dict[int, tuple[str, bool, bool]] = {}

        def take(c: int) -> None:
            left, value = pending[c]
            row[c] = value
            if left <= 1:
                del pending[c]
            else:
                pending[c][0] = left - 1

        col = 0
        for cell in tr.find_all(["td", "th"], recursive=False):
            while col in pending:
                take(col)
                col += 1
            text = line_of(cell)
            if is_nav_list(text):
                text = ""
            colspan, rowspan = _span(cell, "colspan"), _span(cell, "rowspan")
            for k in range(colspan):
                value = (text, cell.name == "th", k > 0)
                row[col + k] = value
                if rowspan > 1:
                    pending[col + k] = [rowspan - 1, value]
                elif col + k in pending:
                    del pending[col + k]  # a cell overlapping an old span ends it
            col += colspan
        for c in sorted(c for c in pending if c not in row):
            take(c)
        grid.append(row)
    return grid


def _is_group_nav(trs: list[Tag]) -> bool:
    """The trailing "Elden Ring <group>" navigation table of item pages."""
    if not trs or len(trs) > 2:
        return False
    first = trs[0].find_all(["td", "th"], recursive=False)
    return len(first) == 1 and line_of(first[0]).startswith("Elden Ring ")


def parse_table(table: Tag, caption: str) -> list[Table]:
    """One table (plus any tables nested in its cells, each as its own Table)."""
    nested = [t for t in table.find_all("table") if t.find_parent("table") is table]
    for t in nested:
        t.extract()
    trs = [tr for tr in table.find_all("tr") if tr.find_parent("table") is table]
    out: list[Table] = []
    if not _is_group_nav(trs):
        if not caption:
            cap = table.find("caption")
            caption = line_of(cap) if cap else ""
        grid = [r for r in _grid(trs) if any(v[0] for v in r.values())]
        n_head = 0
        for r in grid:
            if (
                r
                and all(th or not text for text, th, _ in r.values())
                and any(th for _, th, _ in r.values())
            ):
                n_head += 1
            else:
                break
        if n_head == len(grid):
            n_head = min(n_head, 1)
        head, body = grid[:n_head], grid[n_head:]
        width = max((max(r) + 1 for r in grid if r), default=0)
        head_width = max((max(r) + 1 for r in head if r), default=0)
        header = []
        for c in range(width):
            parts: list[str] = []
            for r in head:
                text = r.get(c, ("", False, False))[0]
                if text and (not parts or parts[-1] != text):
                    parts.append(text)
            label = " ".join(parts)
            if head and c >= head_width:
                label = f"Column {c + 1}"
            header.append(label)
        rows = [
            [
                "" if r.get(c, ("", False, False))[2] else r.get(c, ("", False, False))[0]
                for c in range(width)
            ]
            for r in body
        ]
        if rows:
            out.append(Table(caption, header, rows))
    for t in nested:
        out.extend(parse_table(t, ""))
    return out


# ── the walk ──────────────────────────────────────────────────────────────────


def _is_in_page_toc(lst: Tag) -> bool:
    """A table of contents: every item is just a link to an anchor on the same page."""
    items = lst.find_all("li")
    for li in items:
        anchors = li.find_all("a", href=True, recursive=True)
        own = line_of(li, frozenset({"ul", "ol"}))
        if not anchors or not all(a["href"].startswith("#") for a in anchors):
            return False
        if own != " ".join(line_of(a) for a in anchors if a.find_parent("li") is li):
            return False
    return bool(items)


def _tab_caption(tab: Tag, title: str) -> str:
    h = tab.find(["h2", "h3", "h4"])
    return clean_heading(line_of(h), title) if h else ""


def _filter_upgrade_tabs(content: Tag, title: str) -> None:
    """In a per-weapon upgrade widget (it has a "Max Upgrades" tab, which already holds
    every affinity's max-level row), keep the Max and standard tabs and drop the rest."""
    parents = {id(t.parent): t.parent for t in content.select("div.tabcontent")}
    for parent in parents.values():
        tabs = parent.find_all("div", class_="tabcontent", recursive=False)
        caps = [(t, _tab_caption(t, title).lower()) for t in tabs]
        if any("max upgrades" in c for _, c in caps):
            for t, c in caps:
                if "max upgrades" not in c and "standard upgrades" not in c:
                    t.decompose()


class _Walker:
    def __init__(self, title: str, dialogue: set[str], descriptions: set[str]) -> None:
        self.title = title
        self.sections = [Section([], [])]
        self.path: list[tuple[int, str]] = []
        self.labels: set[str] = {"", *RESERVED_LABELS}
        self.tab_caption: str | None = None  # set inside a tab
        self.dialogue = dialogue
        self.descriptions = descriptions
        self.kept_descriptions: set[str] = set()  # left in a headed section of the body

    def own_chunk_copy(self, el: Tag) -> bool:
        """True for a body copy of a dialogue line, or of an item description in the intro;
        those get chunks of their own. A description under its own heading (e.g. "Lore Items
        Related to Ranni > Dark Moon Ring") stays in that section instead."""
        if el.name != "blockquote" and "lineleft" not in (el.get("class") or []):
            return False
        key = normalise(el.get_text(separator=" ", strip=True))
        if key in self.dialogue:
            return True
        if key in self.descriptions:
            if not self.sections[-1].path:
                return True
            self.kept_descriptions.add(key)
        return False

    def emit(self, block: Block) -> None:
        self.sections[-1].blocks.append(block)

    def heading(self, el: Tag) -> None:
        text = clean_heading(line_of(el), self.title)
        if self.tab_caption is not None:
            self.tab_caption = text  # captions this tab's tables; the heading still opens a section
        if not text:
            return
        level = HEADING_LEVELS[el.name]
        names = [t for lvl, t in self.path if lvl < level] + [text]
        levels = [lvl for lvl, _ in self.path if lvl < level] + [level]
        base, n = names[-1], 2
        while SECTION_SEP.join(names) in self.labels:
            names[-1] = f"{base} ({n})"
            n += 1
        self.labels.add(SECTION_SEP.join(names))
        self.path = list(zip(levels, names, strict=True))
        self.sections.append(Section(list(names), []))

    def paragraph(self, nodes, kind: str = "paragraph") -> None:
        text = text_of(nodes)
        if text and not is_nav_list(text):
            self.emit(Block(kind, text=text, links=_links(nodes)))

    def list_block(self, lst: Tag) -> None:
        items: list[tuple[int, str]] = []

        def rec(node: Tag, depth: int) -> None:
            for child in node.children:
                if not isinstance(child, Tag):
                    continue
                if child.name in ("ul", "ol"):
                    rec(child, depth + 1)
                elif child.name == "li":
                    own = line_of(child, frozenset({"ul", "ol"}))
                    if own and not is_nav_list(own):
                        items.append((depth, own))
                    for sub in child.find_all(["ul", "ol"]):
                        if sub.find_parent("li") is child:
                            rec(sub, depth + 1)

        rec(lst, 0)
        top = [t for d, t in items if d == 0]
        if items and not is_category_nav(top) and not _is_in_page_toc(lst):
            self.emit(Block("list", items=items, links=_links([lst])))

    def table(self, el: Tag) -> None:
        for table in parse_table(el, self.tab_caption or ""):
            self.emit(Block("table", table=table, links=_links([el])))

    def element(self, el: Tag) -> None:
        name = el.name
        classes = el.get("class") or []
        if self.own_chunk_copy(el):
            return
        if name in HEADING_LEVELS:
            self.heading(el)
        elif name == "table":
            self.table(el)
        elif name in ("ul", "ol"):
            self.list_block(el)
        elif name == "blockquote":
            self.paragraph([el], "quote")
        elif name in ("p", "h1", "h5", "h6", "pre") and not el.find(_BLOCK_CHILDREN):
            self.paragraph([el])
        elif "tabcontent" in classes:
            outer, self.tab_caption = self.tab_caption, ""
            self.walk(el)
            self.tab_caption = outer
        else:
            self.walk(el)

    def walk(self, container: Tag) -> None:
        inline: list = []
        for child in container.children:
            if isinstance(child, _SKIP_STRINGS):
                continue
            if isinstance(child, NavigableString) or (
                child.name in _INLINE and not child.find(_BLOCK_CHILDREN)
            ):
                inline.append(child)
                continue
            if inline:
                self.paragraph(inline)
                inline = []
            self.element(child)
        if inline:
            self.paragraph(inline)


def _block_chars(block: Block) -> int:
    n = len(block.text) + sum(len(t) for _, t in block.items)
    if block.table:
        n += sum(len(h) for h in block.table.header)
        n += sum(len(c) for row in block.table.rows for c in row)
    return n


def parse_page(html: str, entry: PageEntry) -> PageRecord:
    soup = BeautifulSoup(html, "lxml")
    breadcrumb = [normalise(c) for c in extract_breadcrumb(soup)]
    title = normalise(extract_title(soup))
    strip_noise(soup)

    infobox = extract_infobox(soup)
    stats = extract_stats(soup)
    dialogue = extract_dialogue(soup)
    descriptions = extract_item_descriptions(soup)
    image_url = extract_image_url(soup)

    content = soup.find(id="wiki-content-block") or soup.body or soup
    for selector in PARSE_NOISE:
        for el in content.select(selector):
            el.decompose()
    _filter_upgrade_tabs(content, title)
    # Speech tables hold the dialogue chunk's lines; the walker never sees inside tables.
    for quote in content.select("table blockquote"):
        if normalise(quote.get_text(separator=" ", strip=True)) in set(dialogue):
            quote.decompose()

    walker = _Walker(title, set(dialogue), set(descriptions))
    walker.walk(content)
    descriptions = [d for d in descriptions if d not in walker.kept_descriptions]
    body_len = sum(_block_chars(b) for s in walker.sections for b in s.blocks)

    return PageRecord(
        url=entry.url,
        title=title,
        aliases=list(entry.aliases),
        category=infer_category(breadcrumb, entry.category_hint),
        doc_type=detect_doc_type(title, breadcrumb, body_len),
        breadcrumb=breadcrumb,
        image_url=image_url,
        infobox=infobox,
        stats=stats,
        dialogue=dialogue,
        item_descriptions=descriptions,
        sections=walker.sections,
    )
