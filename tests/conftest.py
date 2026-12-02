"""Shared test helpers: fixture pages, a fake client and a page chain."""

import pathlib

from books_crawler.crawl import BASE_URL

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
