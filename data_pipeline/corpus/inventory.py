"""Inventory: which cache files are wiki pages, under which canonical URL.

A page is a cache file whose `<link rel="canonical">` names a wiki content URL. Files are
grouped by their normalised canonical URL; each group is one page, read from its newest
file. The other URLs that led to a group's files (the old crawl manifest, and every link in
the cached pages whose target is a cached file) become the page's aliases.
"""

from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from corpus.urls import WIKI_HOST, is_wiki_page, normalise_url, to_absolute

_LINK_TAG = re.compile(r"<link\b[^>]*>", re.I)
_REL_CANONICAL = re.compile(r"""\brel\s*=\s*["']?canonical\b""", re.I)
_HREF = re.compile(r"""\bhref\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)


@dataclass
class PageEntry:
    url: str  # normalised canonical URL
    file: str  # chosen cache file name (newest mtime in the group)
    aliases: list[str]  # other normalised URLs resolving here, sorted
    category_hint: str  # discovered_urls.jsonl category, else "lore"
    conflict: bool  # files in the group differ in content text


def cache_name(url: str) -> str:
    """The file name the old crawler cached `url` under."""
    return f"{hashlib.md5(url.encode()).hexdigest()}.html"


def _slug_words(url: str) -> tuple[str, ...]:
    """The lowercase words of a URL's last path segment, in order."""
    return tuple(re.findall(r"[a-z0-9']+", url.rsplit("/", 1)[-1].replace("+", " ").lower()))


def canonical_url(html: str) -> str | None:
    """The page's normalised canonical URL, or None (missing, or another site)."""
    for tag in _LINK_TAG.findall(html):
        if not _REL_CANONICAL.search(tag):
            continue
        m = _HREF.search(tag)
        if not m:
            return None
        url = normalise_url(html_lib.unescape(m.group(1) or m.group(2) or ""))
        return url if urlparse(url).netloc == WIKI_HOST else None
    return None


def _hrefs(html: str):
    for m in _HREF.finditer(html):
        yield html_lib.unescape(m.group(1) or m.group(2) or "")


def content_digest(html: str) -> str:
    """sha1 of the content block's text, whitespace and quotes normalised."""
    soup = BeautifulSoup(html, "lxml")
    block = soup.find(id="wiki-content-block")
    text = block.get_text(" ", strip=True) if block else ""
    text = text.replace("\xa0", " ").replace("’", "'").replace("‘", "'")
    return hashlib.sha1(" ".join(text.split()).encode()).hexdigest()


def _manifest(discovered: Path) -> list[dict]:
    if not discovered.exists():
        return []
    rows = []
    for line in discovered.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def build_inventory(cache_dir: Path, discovered: Path) -> tuple[list[PageEntry], dict]:
    """Group the cache into pages. Returns the entries (sorted by URL) and a report dict."""
    files = sorted(cache_dir.glob("*.html"))
    canon: dict[str, str | None] = {}  # file name -> canonical URL (None = no page)
    denied: dict[str, str] = {}  # file name -> its deny-listed canonical URL
    groups: dict[str, list[Path]] = defaultdict(list)
    source_urls: set[str] = set()
    report: dict = {"files": len(files), "no_canonical": 0, "denied": 0, "skipped": []}

    for path in files:
        html = path.read_text(encoding="utf-8", errors="replace")
        url = canonical_url(html)
        for href in _hrefs(html):
            absolute = to_absolute(href)
            if absolute:
                source_urls.add(absolute)
        if url is None:
            report["no_canonical"] += 1
            report["skipped"].append(f"{path.name}: no canonical link")
            canon[path.name] = None
        elif not is_wiki_page(url):
            report["denied"] += 1
            report["skipped"].append(f"{path.name}: denied {url}")
            canon[path.name] = None
            denied[path.name] = url
        else:
            canon[path.name] = url
            groups[url].append(path)

    hints: dict[str, str] = {}
    for row in _manifest(discovered):
        source_urls.add(row["url"])
        if row.get("category"):
            hints.setdefault(normalise_url(row["url"]), row["category"])

    # every URL that reaches a deny-listed page, so the report can tell dropped-on-purpose pages
    # of today's corpus from lost ones
    denied_urls = set(denied.values())
    aliases: dict[str, set[str]] = defaultdict(set)
    by_words: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for url in groups:
        by_words[tuple(sorted(_slug_words(url)))].append(url)
    for source in source_urls:
        if cache_name(source) in denied:
            denied_urls.add(normalise_url(source))
        if cache_name(source) not in canon:
            # never cached: an alias of the one page whose title has the same words in another
            # order ("Castle Redmane" -> Redmane Castle). Case-only variants are skipped: tags
            # match case-sensitively and lowercase titles are prose words ("glaive").
            variant = normalise_url(source)
            words = _slug_words(variant)
            pages = by_words.get(tuple(sorted(words)), [])
            if len(pages) == 1 and is_wiki_page(variant) and words != _slug_words(pages[0]):
                aliases[pages[0]].add(variant)
        target = canon.get(cache_name(source))
        if target:
            variant = normalise_url(source)
            if variant != target:
                aliases[target].add(variant)

    entries: list[PageEntry] = []
    for url in sorted(groups):
        group = sorted(groups[url], key=lambda p: (p.stat().st_mtime, p.name))
        conflict = False
        if len(group) > 1:
            digests = {
                content_digest(p.read_text(encoding="utf-8", errors="replace")) for p in group
            }
            conflict = len(digests) > 1
        names = sorted(aliases[url])
        hint = next((hints[u] for u in [url, *names] if u in hints), "lore")
        entries.append(PageEntry(url, group[-1].name, names, hint, conflict))

    report["pages"] = len(entries)
    report["conflicts"] = [e.url for e in entries if e.conflict]
    report["denied_urls"] = sorted(denied_urls)
    return entries, report
