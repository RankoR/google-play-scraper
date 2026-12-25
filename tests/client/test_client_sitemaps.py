import gzip

import httpx
import pytest

from google_play_scraper import HttpStatusError, NetworkError, ParsingError, QuotaExceeded
from google_play_scraper.internal import request as request_module
from tests.fixtures import robots_txt, sitemap_index_xml, sitemap_xml

SITE = "https://play.google.com"
FIRST = f"{SITE}/sitemaps/example-0.xml.gz"
SECOND = f"{SITE}/sitemaps/example-1.xml.gz"
APP = f"{SITE}/store/apps/details?id=com.example.app"


def test_reads_every_index_that_robots_txt_names(play):
    play.answer(
        robots_txt("index-0.xml", "index-1.xml", "index-0.xml"),
        sitemap_index_xml(FIRST),
        sitemap_index_xml(SECOND),
    )
    assert play.sitemap_index() == [FIRST, SECOND]
    paths = ["/robots.txt", "/sitemaps/index-0.xml", "/sitemaps/index-1.xml"]
    assert [request.path for request in play.requests] == paths
    assert all(request.method == "GET" and request.params == {} for request in play.requests)


def test_the_field_name_in_robots_txt_can_have_any_case(play):
    play.answer(f"SITEMAP:{SITE}/sitemaps/example.xml\r\n", sitemap_index_xml(FIRST))
    assert play.sitemap_index() == [FIRST]


FOREIGN = "Sitemap: https://example.test/sitemaps/index.xml\n"


def test_an_index_on_another_host_is_never_requested(play, caplog):
    play.answer(FOREIGN + robots_txt("example.xml"), sitemap_index_xml(FIRST))
    assert play.sitemap_index() == [FIRST]
    assert [request.path for request in play.requests][1:] == ["/sitemaps/example.xml"]
    assert len(caplog.records) == 1


@pytest.mark.parametrize(
    "robots", ["", "User-agent: *\n", FOREIGN, robots_txt("a/../../x.xml"), robots_txt("x.txt")]
)
def test_robots_txt_without_an_index_is_an_error(play, robots):
    with pytest.raises(ParsingError):
        play.answer(robots).sitemap_index()


def test_files_outside_the_sitemap_directory_are_skipped(play):
    foreign = "https://example.test/sitemaps/example-2.xml.gz"
    play.answer(robots_txt("index.xml"), sitemap_index_xml(FIRST, foreign, SECOND))
    assert play.sitemap_index() == [FIRST, SECOND]
    play.answer(robots_txt("index.xml"), sitemap_index_xml(foreign))
    with pytest.raises(ParsingError):
        play.sitemap_index()


def test_an_index_that_fails_makes_the_list_fail(play):
    play.answer(robots_txt("index-0.xml", "index-1.xml"), sitemap_index_xml(FIRST), 500)
    with pytest.raises(HttpStatusError):
        play.sitemap_index()


@pytest.mark.parametrize("pack", [str.encode, lambda text: gzip.compress(text.encode())])
def test_reads_a_file_packed_or_not(play, pack):
    (entry,) = play.answer(pack(sitemap_xml(APP))).sitemap(FIRST)
    assert entry.model_dump(mode="json") == {
        "url": APP, "kind": "application", "app_id": "com.example.app",
    }
    (request,) = play.requests
    assert (request.method, request.path) == ("GET", "/sitemaps/example-0.xml.gz")
    assert request.params == {}


@pytest.mark.parametrize(
    "path, kind",
    [
        ("/store/apps/details?id=com.example.app", "application"),
        ("/pc-store/games/details?id=com.example.app", "pc_game"),
        ("/store/books/details/Example_Book?id=EXAMPLE", "book"),
        ("/store/audiobooks/details/Example?id=EXAMPLE", "audiobook"),
        ("/store/books/series?id=EXAMPLE", "series"),
        ("/store/audiobooks/series?id=EXAMPLE", "series"),
        ("/store/books/container/books_series_EXAMPLE_free", "book_list"),
        ("/store/info/name/Example_Author?id=example", "author"),
        ("/store/info/name?id=example", "author"),
        ("/store/apps/editorial?id=example", "editorial"),
        ("/store/apps/eventdetails/1000000000000000001", "event"),
        ("/store/future/details?id=example", "other"),
        ("/", "other"),
    ],
)
def test_tells_the_kinds_of_pages_apart(play, path, kind):
    (entry,) = play.answer(sitemap_xml(SITE + path)).sitemap(FIRST)
    assert (str(entry.url), entry.kind) == (SITE + path, kind)
    has_app = kind in ("application", "pc_game")
    assert entry.app_id == ("com.example.app" if has_app else None)


def test_unusual_addresses_do_not_break_a_file(play, caplog):
    play.answer(
        sitemap_xml(
            f"{SITE}/store/apps/details?hl=en&amp;id=com.example.app",
            "not an address",
            f"{SITE}/store/apps/details?hl=en&#38;id=com.example.app",
            f"{SITE}/store/apps/details",
            "https://example.test/store/apps/details?id=com.example.app",
        )
    )
    assert [(entry.kind, entry.app_id) for entry in play.sitemap(FIRST)] == [
        ("application", "com.example.app"), ("application", None), ("other", None),
    ]
    assert len(caplog.records) == 2


def test_an_empty_file_has_no_pages(play):
    assert play.answer(sitemap_xml()).sitemap(FIRST) == []


@pytest.mark.parametrize(
    "document",
    [
        "",
        "<html><body>not found</body></html>",
        sitemap_index_xml(FIRST),
        sitemap_xml(APP)[:-5],
        sitemap_xml("not an address"),
        sitemap_xml(APP).replace("loc>", "address>"),
    ],
)
def test_an_unknown_format_is_an_error(play, document):
    with pytest.raises(ParsingError):
        play.answer(document).sitemap(FIRST)


@pytest.mark.parametrize("cut", [slice(-8), slice(12)])
def test_a_damaged_file_is_an_error(play, cut):
    with pytest.raises(ParsingError, match="gzip"):
        play.answer(gzip.compress(sitemap_xml(APP).encode())[cut]).sitemap(FIRST)


def test_a_small_file_cannot_fill_the_memory(play, monkeypatch):
    document = sitemap_xml(APP).encode()
    play.answer(gzip.compress(document), gzip.compress(document + b" "))
    monkeypatch.setattr(request_module, "MAX_UNPACKED_SIZE", len(document))
    assert len(play.sitemap(FIRST)) == 1
    with pytest.raises(ParsingError, match="unpacks to more"):
        play.sitemap(FIRST)


@pytest.mark.parametrize(
    "file",
    [
        "",
        "example-0.xml.gz",
        f"{SITE}/sitemaps/index.xml",
        f"{SITE}/sitemaps/../store/x.xml.gz",
        f"{SITE}/sitemaps/x.xml.gz?next=1",
        f"{SITE}/sitemaps/x.xml.gz\n",
        "https://example.test/sitemaps/example-0.xml.gz",
        f"{SITE}.example.test/sitemaps/example-0.xml.gz",
    ],
)
def test_another_address_is_rejected_without_a_request(play, file):
    with pytest.raises(ValueError, match="sitemaps"):
        play.sitemap(file)


@pytest.mark.parametrize(
    "answer, error",
    [(404, HttpStatusError), (429, QuotaExceeded), (httpx.ConnectError("no route"), NetworkError)],
)
def test_a_failed_download_is_an_error(play, answer, error):
    with pytest.raises(error):
        play.answer(answer).sitemap(FIRST)
