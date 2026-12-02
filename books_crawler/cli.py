"""Command line entry point: crawl books.toscrape.com and stream it into a CSV."""

import argparse
import csv
import sys
from collections.abc import Iterator
from decimal import Decimal

from .crawl import ShortCrawlError, crawl
from .fetch import FetchError, HttpClient
from .parse import Book, ParseError

#: How the crawler identifies itself to books.toscrape.com.
UA = "books-crawler/1.0 (learning project for superpowers workflow)"

#: Column order of the written CSV file.
FIELDS = ["title", "price", "rating", "in_stock", "url"]


def _row(book: Book) -> dict[str, object]:
    """Map a :class:`Book` onto the values the CSV columns hold."""
    price: Decimal = book.price
    return {
        "title": book.title,
        "price": f"{price:.2f}",
        "rating": book.rating,
        "in_stock": "true" if book.in_stock else "false",
        "url": book.url,
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="books_crawler",
        description="Crawl books.toscrape.com and write the books to a CSV file.",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=50,
        help="how many listing pages to crawl (default: 50)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="seconds to wait between two requests (default: 1.0)",
    )
    parser.add_argument(
        "--out",
        default="books.csv",
        help="path of the CSV file to write (default: books.csv)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None, client_factory=None) -> int:
    """Crawl the listing chain and write every book to ``--out`` as a CSV.

    The file is written as the crawl yields books, so a long crawl produces a
    usable file as it goes, and the rows written before a failure are kept:
    the file is always flushed and closed before the failure is reported.
    ``client_factory`` is called without arguments and returns the client to
    crawl with; when it is ``None`` a :class:`~books_crawler.fetch.HttpClient`
    is built from ``--delay``.

    Returns ``0`` on a complete crawl and ``1`` when the crawl failed; the
    failure itself is reported on stderr, with the number of rows that did make
    it to the file.
    """
    args = _parse_args(argv)
    client = client_factory() if client_factory else HttpClient(UA, delay=args.delay)

    books: Iterator[Book] = crawl(client, max_pages=args.pages)

    rows = 0
    failure: str | None = None
    fh = open(args.out, "w", encoding="utf-8", newline="")
    try:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        for book in books:
            writer.writerow(_row(book))
            rows += 1
    except FetchError as exc:
        # ``str(exc)`` opens with "GET <url>", and the line already names the URL
        # via ``exc.url``; drop that leading part so it is printed only once.
        failure = f"Lỗi tại {exc.url}: {str(exc).removeprefix(f'GET {exc.url} ')}"
    except ParseError as exc:
        # ``str(exc)`` ends with "(page: <url>)", which the line already names
        # via ``exc.page_url``; drop that trailing part for the same reason.
        failure = (
            f"Lỗi tại {exc.page_url}: "
            f"{str(exc).removesuffix(f' (page: {exc.page_url})')}"
        )
    except ShortCrawlError as exc:
        failure = (
            f"Lỗi: chỉ crawl được {exc.pages_crawled}/{exc.pages_requested} trang"
        )
    finally:
        # The rows written so far have to be safely on disk before the failure
        # is reported, so the file is closed here rather than buffered in memory.
        fh.close()

    if failure is not None:
        print(f"Đã lưu {rows} dòng. {failure}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
