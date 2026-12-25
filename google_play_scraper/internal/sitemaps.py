"""The sitemaps that Google Play publishes for crawlers."""

import logging
import re
from typing import Dict, Iterator, List, Optional, Tuple
from xml.sax.saxutils import unescape

from .extractor import url
from .listing import BASE_URL, query_param
from .operation import HttpRequest, Operation
from ..constants import SitemapKind
from ..exceptions import ParsingError
from ..models import SitemapEntry

logger = logging.getLogger(__name__)

# Only files in this directory are requested, whatever an index or a caller names.
INDEX_FILE = re.compile(re.escape(BASE_URL) + r"(/sitemaps/[\w.-]+\.xml)", re.ASCII)
SITEMAP_FILE = re.compile(re.escape(BASE_URL) + r"(/sitemaps/[\w.-]+\.xml\.gz)", re.ASCII)

# Kinds of the store pages by the first three parts of their paths.
KINDS: Dict[Tuple[str, ...], SitemapKind] = {
    ("store", "apps", "details"): SitemapKind.APPLICATION,
    ("pc-store", "games", "details"): SitemapKind.PC_GAME,
    ("store", "books", "details"): SitemapKind.BOOK,
    ("store", "audiobooks", "details"): SitemapKind.AUDIOBOOK,
    ("store", "books", "series"): SitemapKind.SERIES,
    ("store", "audiobooks", "series"): SitemapKind.SERIES,
    ("store", "books", "container"): SitemapKind.BOOK_LIST,
    ("store", "info", "name"): SitemapKind.AUTHOR,
    ("store", "apps", "editorial"): SitemapKind.EDITORIAL,
    ("store", "apps", "eventdetails"): SitemapKind.EVENT,
}


def fetch_sitemap_index() -> Operation[List[str]]:
    # One index holds at most 50,000 files, so their number grows with the catalogue.
    files: List[str] = []
    for path in parse_robots((yield file_request("/robots.txt"))):
        files.extend(parse_sitemap_index((yield file_request(path))))
    return files


def fetch_sitemap(file: str) -> Operation[List[SitemapEntry]]:
    match = SITEMAP_FILE.fullmatch(file) if isinstance(file, str) else None
    if match is None:
        raise ValueError(f"file must be {BASE_URL}/sitemaps/<name>.xml.gz: {file!r}")
    return parse_sitemap((yield file_request(match[1])))


def file_request(path: str) -> HttpRequest:
    return HttpRequest("GET", path, {}, localized=False)


def parse_robots(robots: str) -> List[str]:
    """Returns the paths of the index files that `robots.txt` names."""
    paths = []
    for line in robots.splitlines():
        field, _, address = line.partition(":")
        if field.strip().lower() != "sitemap":
            continue
        match = INDEX_FILE.fullmatch(address.strip())
        if match is None:
            logger.warning("sitemap_index: skipping an index outside the sitemap directory")
        elif match[1] not in paths:
            paths.append(match[1])
    if not paths:
        raise ParsingError("Unexpected robots.txt: it names no sitemap index")
    return paths


def parse_sitemap_index(document: str) -> List[str]:
    files = []
    for address in read_locations(document, "sitemapindex"):
        if SITEMAP_FILE.fullmatch(address):
            files.append(address)
        else:
            logger.warning("sitemap_index: skipping a file outside the sitemap directory")
    if not files:
        raise ParsingError("Unexpected sitemap index: it lists no sitemap files")
    return files


def parse_sitemap(document: str) -> List[SitemapEntry]:
    addresses = list(read_locations(document, "urlset"))
    entries = []
    for address in addresses:
        entry = read_entry(address)
        if entry is None:
            logger.warning("sitemap: skipping an unreadable address")
        else:
            entries.append(entry)
    if addresses and not entries:
        raise ParsingError("Unexpected sitemap: no readable address")
    return entries


def read_locations(document: str, root: str) -> Iterator[str]:
    """Yields the text of each `<loc>` element.

    The format is fixed and flat, and almost all of a file is about 400 language links
    for each page. This scan for the one needed element avoids a tree of 8 MB.
    """
    _, _, rest = document.partition(f"<{root}")
    _, _, rest = rest.partition(">")
    # A missing end tag means that the document was cut off.
    content, end, _ = rest.rpartition(f"</{root}>")
    if not end:
        raise ParsingError(f"Unexpected sitemap: no complete {root} element")
    found = re.findall(r"<loc>(.*?)</loc>", content, re.DOTALL)
    if content.strip() and not found:
        raise ParsingError("Unexpected sitemap: no addresses")
    for address in found:
        yield unescape(address.strip(), {"&quot;": '"', "&apos;": "'"})


def read_entry(address: str) -> Optional[SitemapEntry]:
    # The format has no numbers of characters such as `&#38;`. They stay undecoded, so
    # the address would silently be a wrong one.
    page = None if "&#" in address else url(address)
    if page is None:
        return None
    kind = SitemapKind.OTHER
    if page.host == "play.google.com":
        kind = KINDS.get(tuple((page.path or "").split("/")[1:4]), SitemapKind.OTHER)
    has_app = kind in (SitemapKind.APPLICATION, SitemapKind.PC_GAME)
    return SitemapEntry(
        url=page, kind=kind, app_id=query_param(str(page), "id") if has_app else None
    )
