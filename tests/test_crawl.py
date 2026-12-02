import pathlib

import pytest

from books_crawler.crawl import BASE_URL, ShortCrawlError, crawl

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
PAGE_2_URL = "https://books.toscrape.com/catalogue/page-2.html"
PAGE_3_URL = "https://books.toscrape.com/catalogue/page-3.html"


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class FakeClient:
    def __init__(self, pages: dict[str, str]):
        self.pages = pages
        self.calls: list[str] = []

    def get(self, url: str) -> str:
        self.calls.append(url)
        return self.pages[url]


def chain() -> FakeClient:
    return FakeClient(
        {
            BASE_URL: read("page-1.html"),
            PAGE_2_URL: read("page-2.html"),
            PAGE_3_URL: read("page-50.html"),
        }
    )


def test_follows_chain_to_the_end():
    client = chain()
    books = list(crawl(client))
    assert len(books) == 60
    assert client.calls == [BASE_URL, PAGE_2_URL, PAGE_3_URL]


def test_stops_after_max_pages():
    client = chain()
    assert len(list(crawl(client, max_pages=2))) == 40
    assert len(client.calls) == 2


def test_short_chain_raises_when_fewer_pages_than_requested():
    with pytest.raises(ShortCrawlError) as excinfo:
        list(crawl(chain(), max_pages=50))
    assert excinfo.value.pages_crawled == 3
    assert excinfo.value.pages_requested == 50
