"""Wiki URL rules: absolute links, the deny-list of non-content pages, normalisation."""

from __future__ import annotations

from urllib.parse import unquote, urlparse

BASE_URL = "https://eldenring.wiki.fextralife.com"
WIKI_HOST = "eldenring.wiki.fextralife.com"

# Moved from the old common.py (the crawler's deny-list). M4c admits the front page,
# /Elden+Ring+Wiki: the old crawl kept it under /Elden+Ring.
SKIP_PATHS: frozenset[str] = frozenset(
    {
        "/Interactive+Map",
        "/Maps",
        "/Patch+Notes",
        "/Controls",
        "/Multiplayer+Coop+and+Online",
        "/Online+Information",
        "/PvP",
        "/PvE+Builds",
        "/PvP+Builds",
        "/Builds",
        "/Player+Trade",
        "/Build+Calculator",
        "/Summon+Range+Calculator",
        "/New+Game+Plus",
        "/Nightreign",
        "/Elden+Ring+Movie",
        "/Elden+Ring+Tarnished+Edition",
        "/Multiplayer+Items",
        "/Gestures",
        "/Rebirth",
        "/todo",
        "/Trophy+&+Achievement+Guide",
        "/Wiki+Shop",
        "/Covenants",
        "/Passive+Effects",
    }
)

SKIP_URL_FRAGMENTS: tuple[str, ...] = (
    "action=",
    "/Shop",
    "/forums",
    "/news",
    "/blog",
    "?",
    "#",
)

# Other fextralife wikis that may appear as cross-links (checked on netloc).
SKIP_DOMAINS: frozenset[str] = frozenset(
    {
        "fextralife.com",
        "darksouls3.wiki.fextralife.com",
        "darksouls.wiki.fextralife.com",
        "bloodborne.wiki.fextralife.com",
        "sekiro.wiki.fextralife.com",
    }
)


def to_absolute(href: str) -> str | None:
    """Convert any href to a clean absolute URL, or None if invalid (moved verbatim)."""
    if not href:
        return None
    href = href.strip()
    if href.startswith("//"):
        href = "https:" + href
    elif href.startswith("/"):
        href = BASE_URL + href
    elif not href.startswith("http"):
        return None
    return href.split("#")[0].rstrip("/") or None


def is_wiki_page(url: str) -> bool:
    """True if this is an Elden Ring wiki content URL (moved from common.py; front page in M4c)."""
    if not url:
        return False
    parsed = urlparse(url)
    if parsed.netloc != WIKI_HOST:
        return False
    if parsed.netloc in SKIP_DOMAINS:
        return False
    path = parsed.path.rstrip("/")
    if not path:
        return False
    if path in SKIP_PATHS:
        return False
    # Reject image / file URLs
    if path.startswith("/file/") or path.lower().endswith(
        (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".pdf")
    ):
        return False
    if parsed.query:
        return False
    if any(frag in url for frag in SKIP_URL_FRAGMENTS):
        return False
    return True


def normalise_url(url: str) -> str:
    """One spelling per page: percent-decoded, curly apostrophes straight, spaces as `+`,
    no fragment, no trailing slash. Case is kept (the wiki's URLs are case-sensitive)."""
    url = unquote(url.strip().split("#", 1)[0])
    url = url.replace("’", "'").replace("‘", "'").replace(" ", "+")
    return url.rstrip("/")
