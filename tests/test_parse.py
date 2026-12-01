import pathlib
from decimal import Decimal

from books_crawler.parse import Book, parse_page

BASE = "https://books.toscrape.com/"
FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_page_1_has_20_books():
    assert len(parse_page(read("page-1.html"), BASE).books) == 20


def test_first_book_matches_site():
    book = parse_page(read("page-1.html"), BASE).books[0]
    assert book == Book(
        title="A Light in the Attic",
        price=Decimal("51.77"),
        rating=3,
        in_stock=True,
        url="https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
    )


def test_titles_come_from_attribute_not_truncated_text():
    books = parse_page(read("page-1.html"), BASE).books
    assert not any(b.title.endswith("...") for b in books)


def test_html_entities_are_decoded():
    titles = [b.title for b in parse_page(read("page-1.html"), BASE).books]
    assert "Shakespeare's Sonnets" in titles


def test_ratings_are_one_to_five():
    books = parse_page(read("page-1.html"), BASE).books
    assert {b.rating for b in books} <= {1, 2, 3, 4, 5}
    assert max(b.rating for b in books) == 5
