"""Command line entry point: crawl books.toscrape.com and stream it into a CSV."""

import argparse
import csv
from collections.abc import Iterator
from decimal import Decimal

from .crawl import crawl
from .fetch import HttpClient
from .parse import Book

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
    usable file as it goes. ``client_factory`` is called without arguments and
    returns the client to crawl with; when it is ``None`` an
    :class:`~books_crawler.fetch.HttpClient` is built from ``--delay``.
    """
    args = _parse_args(argv)
    client = client_factory() if client_factory else HttpClient(UA, delay=args.delay)

    books: Iterator[Book] = crawl(client, max_pages=args.pages)
    with open(args.out, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        for book in books:
            writer.writerow(_row(book))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
