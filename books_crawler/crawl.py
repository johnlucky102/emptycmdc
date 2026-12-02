"""Walk the books.toscrape.com listing chain and yield every book in it."""

import sys
from collections.abc import Iterator

from .parse import Book, parse_page

#: Entry point of the crawl: the first listing page.
BASE_URL = "https://books.toscrape.com/"


class ShortCrawlError(Exception):
    """Raised when the chain ends before ``pages_requested`` pages were crawled."""

    def __init__(self, pages_crawled: int, pages_requested: int) -> None:
        super().__init__(
            f"crawl ended after {pages_crawled} of the {pages_requested} "
            f"requested pages"
        )
        self.pages_crawled = pages_crawled
        self.pages_requested = pages_requested


def crawl(client, max_pages: int | None = None) -> Iterator[Book]:
    """Yield the books of the listing chain, page after page.

    ``client`` only has to provide ``get(url) -> str``; everything about how the
    page is fetched (user agent, timeout, politeness delay, retries) belongs to
    it. Each page's ``li.next`` link decides where the walk continues.

    ``max_pages`` limits how many pages are fetched; ``None`` or a non-positive
    value means walk the chain to its end. When ``max_pages`` is a positive
    number and the chain ends before that many pages were crawled,
    :class:`ShortCrawlError` is raised once the shortfall is known.

    Progress is reported on stderr only, so stdout stays free for the caller's
    own output.
    """
    limit = max_pages if max_pages is not None and max_pages > 0 else None
    denominator = "" if limit is None else f"/{limit}"

    url: str | None = BASE_URL
    pages = 0
    books_so_far = 0
    while url is not None:
        result = parse_page(client.get(url), url)
        pages += 1
        books_so_far += len(result.books)
        print(
            f"page {pages}{denominator} · {books_so_far} books",
            file=sys.stderr,
            flush=True,
        )
        yield from result.books

        if limit is not None and pages >= limit:
            return
        url = result.next_url

    if limit is not None and pages < limit:
        raise ShortCrawlError(pages_crawled=pages, pages_requested=limit)
