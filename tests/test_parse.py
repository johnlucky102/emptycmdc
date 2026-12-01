import pathlib
from decimal import Decimal

import pytest

from books_crawler.parse import Book, ParseError, parse_page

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


PAGE_2 = "https://books.toscrape.com/catalogue/page-2.html"
PAGE_50 = "https://books.toscrape.com/catalogue/page-50.html"

CARD = """<article class="product_pod">
<h3><a href="catalogue/x_1/index.html" title="X">X</a></h3>
<p class="star-rating Three"></p>
<p class="price_color">{price}</p>
<p class="instock availability">In stock</p>
</article>"""


def test_next_url_from_root_page():
    assert parse_page(read("page-1.html"), BASE).next_url == PAGE_2


def test_next_url_resolves_relative_to_current_page():
    assert parse_page(read("page-2.html"), PAGE_2).next_url == (
        "https://books.toscrape.com/catalogue/page-3.html"
    )


def test_last_page_has_no_next_url():
    assert parse_page(read("page-50.html"), PAGE_50).next_url is None


def test_page_without_cards_raises():
    with pytest.raises(ParseError) as excinfo:
        parse_page("<html><body>no products here</body></html>", BASE)
    assert excinfo.value.page_url == BASE


def test_bad_price_raises_with_page_url():
    with pytest.raises(ParseError) as excinfo:
        parse_page(CARD.format(price="not a price"), BASE)
    assert "price" in str(excinfo.value)
    assert excinfo.value.page_url == BASE
